<#
  Valida a stack no Docker e grava tudo em data\validacao.log (o Claude lê esse arquivo).

  Uso, na pasta do projeto:
    powershell -ExecutionPolicy Bypass -File scripts\validar.ps1
    powershell -ExecutionPolicy Bypass -File scripts\validar.ps1 -E2E   # também faz entrevistas curtas (precisa da OPENAI_API_KEY, custa uns US$ 0,20)

  Com chaves de voz no .env (Deepgram ou Groq para STT, DeepInfra para TTS), testa a voz também; com -E2E,
  faz uma entrevista inteira por WebSocket com respostas faladas (áudio gerado pelo TTS).
#>
param([switch]$E2E, [int]$Porta = 8010)

# Acentos e a saída do Docker em UTF-8 (o arquivo é salvo com BOM para o PowerShell 5.1 ler certo)
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force data | Out-Null
$log = Join-Path (Get-Location) "data\validacao.log"
"== validação $(Get-Date -Format s)" | Out-File $log -Encoding utf8

function Escreve([string]$texto) {
    Write-Host $texto
    $texto | Out-File $log -Append -Encoding utf8
}

function Etapa([string]$titulo, [scriptblock]$comando) {
    Write-Host ""
    Write-Host "== $titulo" -ForegroundColor Cyan
    "`n== $titulo" | Out-File $log -Append -Encoding utf8
    & $comando 2>&1 | ForEach-Object { Escreve "$_" }
}

function Api([string]$metodo, [string]$caminho, $corpo = $null) {
    # Invoke-WebRequest + UTF-8 explícito: o Invoke-RestMethod do PowerShell 5.1 lê o JSON como ISO-8859-1
    $params = @{ Method = $metodo; Uri = "http://localhost:$Porta$caminho"; TimeoutSec = 180; UseBasicParsing = $true }
    if ($corpo) {
        $params.Body = [System.Text.Encoding]::UTF8.GetBytes(($corpo | ConvertTo-Json))
        $params.ContentType = "application/json; charset=utf-8"
    }
    $resposta = Invoke-WebRequest @params
    $texto = [System.Text.Encoding]::UTF8.GetString($resposta.RawContentStream.ToArray())
    if ($texto) { $texto | ConvertFrom-Json }
}

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Escreve ".env criado a partir do .env.example (sem chaves). Cole a OPENAI_API_KEY nele."
}

$linhaPorta = (Get-Content .env -ErrorAction SilentlyContinue | Where-Object { $_ -match "^API_PORT=(\d+)" } | Select-Object -First 1)
if ($linhaPorta -and -not $PSBoundParameters.ContainsKey("Porta")) { $Porta = [int]($linhaPorta -replace "^API_PORT=", "") }
Escreve "Porta do app: $Porta"

Etapa "Docker" { docker version --format "cliente {{.Client.Version}}, servidor {{.Server.Version}}" }
Etapa "Build e subida" { docker compose --progress plain up -d --build }

$saude = $null
for ($i = 0; $i -lt 60 -and -not $saude; $i++) {
    try { $saude = Api GET "/api/saude" } catch { Start-Sleep -Seconds 2 }
}
Etapa "Saúde da API" { if ($saude) { $saude | ConvertTo-Json -Depth 5 } else { "A API não respondeu em 2 minutos." } }
$temVoz = $saude -and (@($saude.stt.disponiveis | Where-Object { $_ -ne "local" }).Count -gt 0) -and
          (@($saude.tts.disponiveis | Where-Object { $_ -ne "local" }).Count -gt 0)
Escreve "Voz na nuvem configurada: $temVoz"

Etapa "Tela do app" {
    try {
        $html = (Invoke-WebRequest -Uri "http://localhost:$Porta/" -UseBasicParsing -TimeoutSec 30).Content
        if ($html -match 'id="root"') { "index.html do app React: ok" } else { "ATENÇÃO: / devolveu a página antiga (o build da tela não entrou na imagem)" }
        $js = Invoke-WebRequest -Uri "http://localhost:$Porta/assets/app.js" -UseBasicParsing -TimeoutSec 30
        "app.js: $([math]::Round($js.RawContentLength / 1024)) KB"
    } catch { "Erro: $($_.Exception.Message)" }
}

Etapa "Voz: o que está pronto agora" {
    try {
        # O Kokoro leva alguns segundos para carregar o modelo depois de subir: espera até 2 minutos.
        $t = $null
        for ($i = 0; $i -lt 24; $i++) {
            $t = Api GET "/api/voz/teste?forcar=true"
            if ($t.tts_ok) { break }
            Start-Sleep -Seconds 5
        }
        $t.tts | ForEach-Object { "TTS $($_.nome): $(if ($_.ok) { 'ok' } else { $_.detalhe })" }
        $t.stt | ForEach-Object { "STT $($_.nome): $(if ($_.ok) { 'ok' } else { $_.detalhe })" }
    } catch { "Erro: $($_.Exception.Message)" }
}

Etapa "Importação do bot-interviewer" { docker compose run --rm api python -m app.importer.run }
Etapa "Perfil importado" { try { Api GET "/api/perfil" | ConvertTo-Json } catch { "Erro: $($_.Exception.Message)" } }
Etapa "Gasto do mês" { try { Api GET "/api/uso/mes" | ConvertTo-Json } catch { "Erro: $($_.Exception.Message)" } }
Etapa "Migrações: versão do banco e um banco novo do zero" {
    docker compose exec -T api alembic current
    docker compose exec -T api alembic check
    # Um banco vazio, migrado do zero, tem de bater com os modelos (é o que a demo pública vai usar).
    docker compose exec -T db psql -U tutor -d tutor -q -c "DROP DATABASE IF EXISTS tutor_check" -c "CREATE DATABASE tutor_check"
    docker compose exec -T -e DATABASE_URL=postgresql+psycopg://tutor:tutor@db:5432/tutor_check api sh -c "alembic upgrade head && alembic check"
    docker compose exec -T db psql -U tutor -d tutor -q -c "DROP DATABASE IF EXISTS tutor_check"
}

Etapa "Golden set: importar (o que você já conferiu não muda)" {
    docker compose exec -T api python -m app.golden.importar
}

Etapa "Testes unitários no contêiner" {
    docker compose run --rm --no-deps api sh -c "pip install -q pytest >/dev/null 2>&1; python -m pytest -q"
}
if ($temVoz) {
    Etapa "Voz: cada provedor sintetiza e transcreve uma frase" { docker compose exec -T api python -m app.voice.check }
}

if ($E2E) {
    Etapa "Entrevista de ponta a ponta (RH, 2 temas)" {
        try {
            $r = Api POST "/api/sessoes" @{ etapa = "rh"; max_temas = 2 }
            $id = $r.sessao_id
            "sessão $id"
            $r.mensagens | ForEach-Object { "$($_.papel): $($_.texto)" }
            $respostas = @(
                "Sure. I'm a backend engineer with about six years of experience, mostly with Java and Spring in fintech.",
                "I worked on a payments service where I reduced the latency of the main endpoint by caching card data."
            )
            foreach ($texto in $respostas) {
                "candidato: $texto"
                $r = Api POST "/api/sessoes/$id/respostas" @{ texto = $texto }
                $r.mensagens | ForEach-Object { "$($_.papel): $($_.texto)" }
                if ($r.encerrada) { break }
            }
            if (-not $r.encerrada) { $r = Api POST "/api/sessoes/$id/encerrar"; $r.mensagens | ForEach-Object { "$($_.papel): $($_.texto)" } }
            "encerrada: $($r.encerrada)"
            ($r.avaliacao_md -split "`n" | Select-Object -First 12) -join "`n"
            $d = Api GET "/api/sessoes/$id"
            "turnos salvos: $($d.turnos.Count); respostas com análise: $(($d.turnos | Where-Object { $_.analise }).Count); veredito: $($d.veredito); nota: $($d.nota_geral)"
            Api GET "/api/uso/mes" | ConvertTo-Json
        } catch { "Erro: $($_.Exception.Message) $($_.ErrorDetails.Message)" }
    }
    Etapa "Sessão por WebSocket, respostas digitadas" { docker compose exec -T api python -m app.smoke_ws }
    if ($temVoz) {
        Etapa "Sessão por WebSocket, respostas faladas e persona com voz" { docker compose exec -T api python -m app.smoke_ws --voz }
    }
    Etapa "Evals: análise de inglês contra o golden set e regras da persona" {
        # Usa as respostas conferidas; se ainda não há nenhuma, usa todas (anotação do Claude, sem revisão).
        docker compose exec -T api sh -c 'python -m app.evals.run --langsmith; s=$?; if [ "$s" -eq 1 ]; then python -m app.evals.run --todas --langsmith; fi'
    }
    Etapa "Revisão: fila e resumo" {
        try {
            $resumo = Api GET "/api/revisao/resumo"
            "na fila hoje: $($resumo.na_fila_hoje); cartões de inglês: $($resumo.total.ingles); de Q&A: $($resumo.total.qa)"
            $resumo.erros_frequentes | Select-Object -First 5 | ForEach-Object { "  $($_.vezes)x $($_.regra)" }
        } catch { "Erro: $($_.Exception.Message)" }
    }
}

Etapa "Últimas linhas do log da API" { docker compose logs --tail 120 api }
Escreve "`n== fim. Resultado completo em data\validacao.log"
