param(
    [Parameter(Mandatory = $true)][string]$Port,
    [ValidateSet('pan', 'tilt', 'both')][string]$Axis = 'both'
)

$ErrorActionPreference = 'Stop'
$serial = [System.IO.Ports.SerialPort]::new($Port, 115200)
$serial.ReadTimeout = 5000

function Assert-SerialLine([string]$Expected) {
    $actual = $serial.ReadLine().Trim()
    if ($actual -ne $Expected) {
        throw "Expected '$Expected', got '$actual'"
    }
    Write-Output $actual
}

try {
    $serial.Open()
    Start-Sleep -Milliseconds 400
    $serial.DiscardInBuffer()
    $idle = 'servo-bench GPIO4 pan GPIO5 tilt idle'
    $serial.Write('?')
    Assert-SerialLine $idle
    $axes = if ($Axis -eq 'both') { 'pan', 'tilt' } else { $Axis }
    foreach ($selectedAxis in $axes) {
        $serial.Write($selectedAxis.Substring(0, 1))
        Assert-SerialLine "servo-bench $selectedAxis started"
        Assert-SerialLine "servo-bench $selectedAxis done"
        $serial.Write('?')
        Assert-SerialLine $idle
    }
}
finally {
    $serial.Dispose()
}
