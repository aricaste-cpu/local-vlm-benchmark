[CmdletBinding()]
param(
    [string]$ImagesDir,
    [string]$PromptFile,
    [string]$ResultsDir,
    [string]$Model = 'qwen3-vl:8b-instruct',
    [string]$OllamaUrl = 'http://127.0.0.1:11434',
    [string]$Only,
    [int]$TimeoutSec = 600,
    [bool]$Think = $false,
    [switch]$List
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ImagesDir) { $ImagesDir = if ($env:LOCAL_VLM_IMAGES_DIR) { $env:LOCAL_VLM_IMAGES_DIR } else { Join-Path $scriptDir 'images' } }
if (-not $PromptFile) { $PromptFile = Join-Path $scriptDir 'prompts\prompt_v2.txt' }
if (-not $ResultsDir) { $ResultsDir = Join-Path $scriptDir 'results' }
$extensions = @('.jpg', '.jpeg', '.png', '.webp', '.bmp')
# This schema is sent directly to Ollama's /api/chat `format` field.
$responseSchema = [ordered]@{
    type = 'object'; additionalProperties = $false
    properties = [ordered]@{
        geometria_global = [ordered]@{
            type = 'object'; additionalProperties = $false
            properties = [ordered]@{
                estado = @{ type = 'string'; enum = @('normal', 'anomala') }
                descripcion = @{ type = 'string' }
            }
            required = @('estado', 'descripcion')
        }
        anomalia_estructural_principal = @{ type = 'string' }
        evidencias = @{ type = 'array'; minItems = 3; maxItems = 3; items = @{ type = 'string' } }
        defecto_principal_mas_compatible = @{ type = 'string'; maxLength = 80 }
        confianza_visual = @{ type = 'string'; enum = @('baja', 'media', 'alta') }
        defectos_secundarios = @{ type = 'array'; maxItems = 3; uniqueItems = $true; items = @{ type = 'string'; maxLength = 80 } }
        alternativa = @{ oneOf = @(@{ type = 'null' }, @{ type = 'string'; maxLength = 80 }) }
    }
    required = @('geometria_global', 'anomalia_estructural_principal', 'evidencias', 'defecto_principal_mas_compatible', 'confianza_visual', 'defectos_secundarios', 'alternativa')
}
$generationOptions = [ordered]@{ temperature = 0; num_predict = 512 }

function Assert-StructuredResponse {
    param([Parameter(Mandatory)][string]$Text)
    $value = $Text | ConvertFrom-Json
    $expected = @('geometria_global', 'anomalia_estructural_principal', 'evidencias', 'defecto_principal_mas_compatible', 'confianza_visual', 'defectos_secundarios', 'alternativa')
    $actual = @($value.PSObject.Properties.Name)
    if ($actual.Count -ne $expected.Count -or @($actual | Where-Object { $_ -notin $expected }).Count -gt 0) { throw 'JSON estructurado: campos raiz ausentes o adicionales' }
    $geometryNames = @($value.geometria_global.PSObject.Properties.Name)
    if ($geometryNames.Count -ne 2 -or 'estado' -notin $geometryNames -or 'descripcion' -notin $geometryNames) { throw 'JSON estructurado: geometria_global invalida' }
    if ($value.geometria_global.estado -notin @('normal', 'anomala') -or $value.geometria_global.descripcion -isnot [string]) { throw 'JSON estructurado: estado o descripcion invalidos' }
    foreach ($name in @('anomalia_estructural_principal', 'defecto_principal_mas_compatible')) { if ($value.$name -isnot [string]) { throw "JSON estructurado: $name no es string" } }
    if ($value.defecto_principal_mas_compatible.Length -gt 80) { throw 'JSON semantico: defecto_principal_mas_compatible supera 80 caracteres' }
    $evidence = @($value.evidencias)
    if ($evidence.Count -ne 3 -or @($evidence | Where-Object { $_ -isnot [string] }).Count -gt 0) { throw 'JSON estructurado: evidencias debe contener exactamente 3 strings' }
    # Reject causal or prescriptive language without rewriting the model output.
    $forbiddenEvidence = '(?i)sugiere que|debido a|provocado por|indica una posible causa|causad[oa] por|temperatura|velocidad|recomend|soluci[oó]n|ajustar|reducir|aumentar|calibrar|corregir|por falta de|podr[ií]a deberse|lo que indica|lo que sugiere|posible falla|posible fallo'
    if (@($evidence | Where-Object { $_ -match $forbiddenEvidence }).Count -gt 0) { throw 'JSON semantico: una evidencia contiene causas, soluciones o parametros' }
    if ($value.confianza_visual -notin @('baja', 'media', 'alta')) { throw 'JSON estructurado: confianza_visual invalida' }
    $secondary = @($value.defectos_secundarios)
    if ($null -eq $value.defectos_secundarios -or $secondary.Count -gt 3 -or @($secondary | Where-Object { $_ -isnot [string] -or $_.Length -gt 80 }).Count -gt 0) { throw 'JSON estructurado: defectos_secundarios debe contener 0-3 etiquetas breves' }
    for ($i = 0; $i -lt $secondary.Count; $i++) { for ($j = $i + 1; $j -lt $secondary.Count; $j++) { if ($secondary[$i] -ceq $secondary[$j]) { throw 'JSON semantico: defectos_secundarios contiene duplicados exactos' } } }
    if ($null -ne $value.alternativa) {
        if ($value.alternativa -isnot [string] -or $value.alternativa.Length -gt 80) { throw 'JSON semantico: alternativa debe ser null o una etiqueta de hasta 80 caracteres' }
        if ($value.alternativa -match '[\r\n.!?;:]' -or @($value.alternativa -split '\s+').Count -gt 10) { throw 'JSON semantico: alternativa contiene una explicacion o frase larga' }
    }
    return $value
}

try {
    if (-not (Test-Path -LiteralPath $ImagesDir -PathType Container)) {
        throw "No existe la carpeta de imágenes: $ImagesDir"
    }

    $images = @(Get-ChildItem -LiteralPath $ImagesDir -File | Where-Object {
        $extensions -contains $_.Extension.ToLowerInvariant()
    } | Sort-Object @{ Expression = {
        $number = 0
        if ([int]::TryParse($_.BaseName, [ref]$number)) { $number } else { [int]::MaxValue }
    } }, Name)

    if ($Only) {
        $images = @($images | Where-Object { $_.Name -ieq $Only })
        if ($images.Count -eq 0) { throw "No se encontró '$Only' en $ImagesDir" }
    }
    if ($images.Count -eq 0) { throw 'No se detectaron imágenes compatibles' }

    Write-Host "Imágenes detectadas ($($images.Count)): $($images.Name -join ', ')"
    if ($List) { exit 0 }

    $prompt = (Get-Content -Raw -LiteralPath $PromptFile -Encoding UTF8).Trim()
    if (-not $prompt) { throw "El prompt está vacío: $PromptFile" }

    $tags = Invoke-RestMethod -Method Get -Uri "$($OllamaUrl.TrimEnd('/'))/api/tags" -TimeoutSec 10
    $modelNames = @($tags.models | ForEach-Object { $_.name })
    if ($Model -notin $modelNames -and "$Model`:latest" -notin $modelNames) {
        throw "El modelo '$Model' no está disponible. Modelos detectados: $($modelNames -join ', ')"
    }
    Write-Host "Ollama disponible; modelo encontrado: $Model"

    New-Item -ItemType Directory -Force -Path $ResultsDir | Out-Null
    $failures = 0
    for ($index = 0; $index -lt $images.Count; $index++) {
        $image = $images[$index]
        Write-Host "[$($index + 1)/$($images.Count)] Procesando $($image.Name)..."
        $startedAt = [DateTimeOffset]::UtcNow.ToString('o')
        $timer = [Diagnostics.Stopwatch]::StartNew()
        $responseText = $null
        $thinkingText = $null
        $rawResponse = $null
        $structuredResponse = $null
        $caseError = $null

        try {
            $encoded = [Convert]::ToBase64String([IO.File]::ReadAllBytes($image.FullName))
            $body = @{
                model = $Model
                stream = $false
                think = $Think
                format = $responseSchema
                options = $generationOptions
                messages = @(@{ role = 'user'; content = $prompt; images = @($encoded) })
            } | ConvertTo-Json -Depth 20 -Compress
            $rawResponse = Invoke-RestMethod -Method Post -Uri "$($OllamaUrl.TrimEnd('/'))/api/chat" `
                -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body)) `
                -TimeoutSec $TimeoutSec
            $responseText = $rawResponse.message.content
            $thinkingText = $rawResponse.message.thinking
            if ($rawResponse.done_reason -eq 'length' -and [string]::IsNullOrWhiteSpace($responseText)) {
                throw "Fallo de generación: Ollama terminó con done_reason='length' y message.content vacío"
            }
            if (-not $Think -and $rawResponse.done_reason -eq 'length' -and $responseText.TrimStart().StartsWith('<think>')) {
                throw "Fallo de generación: thinking se filtró dentro de message.content y agotó el límite"
            }
            if ($rawResponse.done_reason -ne 'stop') { throw "Fallo de generación: done_reason='$($rawResponse.done_reason)'" }
            $structuredResponse = Assert-StructuredResponse -Text $responseText
        } catch {
            $caseError = "$($_.Exception.GetType().Name): $($_.Exception.Message)"
            $failures++
        } finally {
            $timer.Stop()
        }

        $result = [ordered]@{
            model = $Model
            image = $image.Name
            image_path = $image.FullName
            prompt = $prompt
            request_settings = [ordered]@{
                endpoint = '/api/chat'
                stream = $false
                think = $Think
                format = 'json_schema'
            }
            response_schema = $responseSchema
            generation_options = $generationOptions
            response = $responseText
            structured_response = $structuredResponse
            thinking = $thinkingText
            duration_seconds = [Math]::Round($timer.Elapsed.TotalSeconds, 3)
            started_at_utc = $startedAt
            error = $caseError
            output_status = if ($null -eq $caseError) { 'valid' } elseif ($null -ne $rawResponse -and -not [string]::IsNullOrWhiteSpace($responseText)) { 'invalid_output' } else { 'error' }
            invalidation_reasons = @(if ($null -ne $caseError -and $null -ne $rawResponse) { $caseError })
            done_reason = if ($null -ne $rawResponse) { $rawResponse.done_reason } else { $null }
            valid_diagnosis = ($null -eq $caseError -and $null -ne $structuredResponse)
            ollama_response = $rawResponse
        }
        $timestamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
        $target = Join-Path $ResultsDir "$($image.BaseName)_$($timestamp)_$([Guid]::NewGuid().ToString('N')).json"
        # -NoClobber fails instead of overwriting if the name already exists.
        $result | ConvertTo-Json -Depth 20 | Out-File -LiteralPath $target -Encoding utf8 -NoClobber
        if ($caseError) { Write-Error -ErrorAction Continue "Error en $($image.Name): $caseError" }
        Write-Host "  Resultado: $target ($($result.duration_seconds) s)"
    }
    if ($failures -gt 0) { exit 1 }
    exit 0
} catch {
    Write-Error -ErrorAction Continue "ERROR: $($_.Exception.Message)"
    exit 2
}
