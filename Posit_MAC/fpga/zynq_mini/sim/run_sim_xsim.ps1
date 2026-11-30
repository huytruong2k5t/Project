param(
    [switch]$Regen,
    [int]$Seed = 20261129
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot  = (Resolve-Path (Join-Path $scriptDir "..\..\..")).Path
$buildDir  = Join-Path $scriptDir "build"
$workDir   = Join-Path $buildDir "xsim_work"
$hexPath   = Join-Path $buildDir "test_vectors.hex"
$vivadoBin = "C:\AMDDesignTools\2026.1\Vivado\bin"

New-Item -ItemType Directory -Force -Path $buildDir, $workDir | Out-Null

if ($Regen -or -not (Test-Path $hexPath)) {
    Write-Host "[1/4] Generating golden vectors in WSL (seed=$Seed)..."
    $wslRepo = "/mnt/" + $repoRoot.Substring(0, 1).ToLower() + ($repoRoot.Substring(2) -replace "\\", "/")
    wsl bash -c "cd '$wslRepo' && mkdir -p fpga/zynq_mini/sim/build && g++ -O2 -std=c++17 -Wall -Wextra -I l1/include fpga/zynq_mini/tools/gen_vectors.cpp -o fpga/zynq_mini/sim/build/gen_vectors && ./fpga/zynq_mini/sim/build/gen_vectors $Seed fpga/zynq_mini/sim/build"
    if ($LASTEXITCODE -ne 0) {
        throw "gen_vectors failed ($LASTEXITCODE)"
    }
} else {
    Write-Host "[1/4] Reusing existing $hexPath"
}

$files = Get-Content (Join-Path $repoRoot "fpga\zynq_mini\rtl\posit_mac_axi.f") |
    Where-Object { $_.Trim() -ne "" } |
    ForEach-Object { "`"$repoRoot\$($_ -replace '/','\')`"" }
$files += "`"$repoRoot\fpga\zynq_mini\sim\tb_posit_mac_axi.sv`""
$files | Set-Content (Join-Path $workDir "files.f") -Encoding ASCII

Push-Location $workDir
try {
    Write-Host "[2/4] Compiling SystemVerilog/Verilog with xvlog..."
    & "$vivadoBin\xvlog.bat" --sv -i "$repoRoot\rtl\mac_f_mo" -i "$buildDir" -f files.f
    if ($LASTEXITCODE -ne 0) { throw "xvlog failed ($LASTEXITCODE)" }

    Write-Host "[3/4] Elaborating tb_posit_mac_axi with xelab..."
    & "$vivadoBin\xelab.bat" tb_posit_mac_axi -s tb_sim
    if ($LASTEXITCODE -ne 0) { throw "xelab failed ($LASTEXITCODE)" }

    Write-Host "[4/4] Running xsim S0-S8..."
    $simOut = cmd /c "`"$vivadoBin\xsim.bat`" tb_sim -R -onfinish quit -testplusarg `"HEX=../test_vectors.hex`" 2>&1"
    $simExit = $LASTEXITCODE
    $simOut | ForEach-Object { Write-Output $_ }
    if ($simExit -ne 0) { throw "xsim failed ($simExit)" }
    if (-not ($simOut -match "SIM_SUMMARY\s+total_pass=\d+\s+total_fail=0\b")) {
        throw "Simulation did not achieve total_fail=0"
    }
    Write-Host "PASS: xsim S0-S8 all passed."
} finally {
    Pop-Location
}
