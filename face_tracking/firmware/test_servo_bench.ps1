param([Parameter(Mandatory = $true)][string]$Port)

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
    $serial.Write('?')
    Assert-SerialLine 'servo-bench GPIO4 idle'
    $serial.Write('t')
    Assert-SerialLine 'servo-bench started'
    Assert-SerialLine 'servo-bench done'
    $serial.Write('?')
    Assert-SerialLine 'servo-bench GPIO4 idle'
}
finally {
    $serial.Dispose()
}
