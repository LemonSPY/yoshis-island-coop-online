param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.]+)?$')][string]$Version,
    [string]$SourceDirectory='D:\smw-coop\yoshis-island-source',
    [string]$CMake='D:\smw-coop\work\build-python\bin\cmake.exe',
    [string]$Ninja='D:\smw-coop\work\build-python\bin\ninja.exe',
    [string]$CompilerDirectory='D:\smw-coop\work\w64devkit\bin',
    [string]$OutputDirectory=(Join-Path $PSScriptRoot '..\release')
)
$ErrorActionPreference='Stop'
$oldPath=$env:PATH
$oldPythonPath=$env:PYTHONPATH
try {
    $env:PATH=$CompilerDirectory+';'+$env:PATH
    $env:PYTHONPATH=Split-Path (Split-Path $CMake -Parent) -Parent
    $build=Join-Path $SourceDirectory 'build-online'
    & $CMake -S $SourceDirectory -B $build -DYI_COOP_ONLINE=ON -DSNESRECOMP_NET_ICE=ON "-DSNESRECOMP_BUILD_VERSION=$Version"
    if($LASTEXITCODE -ne 0){throw 'Configure failed'}
    & $Ninja -C $build -j 4 SuperMarioWorld2YoshisIslandSNESRecomp YiOnlineDiagnostics
    if($LASTEXITCODE -ne 0){throw 'Build failed'}
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    $archive=Join-Path $OutputDirectory "yoshi-online-$Version-windows.zip"
    if(Test-Path -LiteralPath $archive){throw 'Release archive exists; use a new version'}
    $exe=Join-Path $build 'SuperMarioWorld2YoshisIslandSNESRecomp.exe'
    Compress-Archive -LiteralPath @($exe,(Join-Path $build 'YiOnlineDiagnostics.exe'),(Join-Path $build 'assets'),(Join-Path $build 'mods')) -DestinationPath $archive
    $manifest=@{
        version=$Version; asset=(Split-Path $archive -Leaf)
        sha256=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        exe_sha256=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
        status='Requires gameplay determinism and network qualification before stable publication'
    }
    [System.IO.File]::WriteAllText((Join-Path $OutputDirectory 'manifest.json'), ($manifest | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
    Write-Output 'Package prepared. Run gameplay/network tests for this build before publishing.'
    Write-Output 'Upload the archive and manifest.json to the matching GitHub release; friends then press Update.'
} finally {
    $env:PATH=$oldPath
    $env:PYTHONPATH=$oldPythonPath
}
