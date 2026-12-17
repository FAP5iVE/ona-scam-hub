$ErrorActionPreference = 'Stop'
python (Join-Path $PSScriptRoot '../../scripts/dbtool.py') rebuild
exit $LASTEXITCODE
