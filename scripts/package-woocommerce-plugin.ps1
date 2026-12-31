# Package upload-ready WordPress/WooCommerce plugin ZIP (excludes tests/ and dev artifacts)
# Output: dist/varizyar-woocommerce.zip

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PluginSrc = Join-Path $RepoRoot "woocommerce-plugin\varizyar-woocommerce"
$DistDir = Join-Path $RepoRoot "dist"
$StageRoot = Join-Path $RepoRoot ".tmp_e2e\plugin-zip-stage"
$StagePlugin = Join-Path $StageRoot "varizyar-woocommerce"
$OutZip = Join-Path $DistDir "varizyar-woocommerce.zip"

if (-not (Test-Path $PluginSrc)) {
    throw "Plugin source directory not found: $PluginSrc"
}

if (Test-Path $StageRoot) { Remove-Item -Recurse -Force $StageRoot }
New-Item -ItemType Directory -Force -Path $StagePlugin, $DistDir | Out-Null

# Copy plugin files excluding tests/ and any hidden/dev files
Get-ChildItem -Path $PluginSrc | Where-Object { $_.Name -ne "tests" -and -not $_.Name.StartsWith(".") } | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $StagePlugin -Recurse -Force
}

if (Test-Path $OutZip) { Remove-Item -Force $OutZip }
Compress-Archive -Path $StagePlugin -DestinationPath $OutZip -CompressionLevel Optimal
Remove-Item -Recurse -Force $StageRoot

$sizeKb = [Math]::Round((Get-Item $OutZip).Length / 1KB, 1)
Write-Host "Packaged WooCommerce plugin: $OutZip ($sizeKb KB)" -ForegroundColor Green
