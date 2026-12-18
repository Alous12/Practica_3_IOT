param([string]$ArduinoJsonPath = '.pio/libdeps/esp32dev/ArduinoJson/src')
$ErrorActionPreference = 'Stop'
$projectPath = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $projectPath
try {
    $jsonPath = $ArduinoJsonPath
    if (-not (Test-Path "$jsonPath/ArduinoJson.h")) {
        throw 'Primero ejecutar: pio run -e esp32dev'
    }
    $commonArgs = @('-std=c++17', '-Wall', '-Wextra', '-I', 'test/luciana/stubs',
                    '-I', 'src', '-I', 'include', '-I', $jsonPath)
    $hardwareSources = @('src/sensors/PirSensor.cpp', 'src/actuators/DoorLock.cpp')
    $tests = @(
        @{ Source = 'test/alejandro/test_pending_publication.cpp'; NoHardware = $true; Extra = @() },
        @{ Source = 'test/alejandro/test_async_report.cpp'; NoHardware = $true; Extra = @('src/app/SmartObject.cpp') },
        @{ Source = 'test/alejandro/test_shadow_ack.cpp'; NoHardware = $true;
           Includes = @('-I', 'test/alejandro/shadow_stubs'); Extra = @('src/net/ShadowClient.cpp') },
        @{ Source = 'test/luciana/test_firmware.cpp'; Extra = @('src/app/SmartObject.cpp') },
        @{ Source = 'test/luciana/test_usb_door.cpp'; Extra = @('src/app/SmartObject.cpp', 'src/settings/OperatingMode.cpp') },
        @{ Source = 'test/ruben/test_hardware.cpp'; Extra = @() },
        @{ Source = 'test/ruben/test_beam.cpp'; NoHardware = $true;
           Extra = @('src/actuators/LaserEmitter.cpp', 'src/sensors/BeamSensor.cpp') },
        @{ Source = 'test/luciana/test_edge.cpp'; Extra = @('src/app/SmartObject.cpp', 'src/rules/AutoLockRule.cpp') },
        @{ Source = 'test/luciana/test_alarm.cpp'; Includes = @('-I', 'test/luciana/alarm_stubs');
           Extra = @('src/app/SmartObject.cpp', 'src/settings/OperatingMode.cpp',
                     'src/rules/AutoLockRule.cpp', 'src/rules/AlarmRule.cpp') },
        @{ Source = 'test/alejandro/test_laser.cpp'; Includes = @('-I', 'test/luciana/alarm_stubs');
           Extra = @('src/app/SmartObject.cpp', 'src/settings/OperatingMode.cpp',
                     'src/settings/IntSetting.cpp', 'src/actuators/LaserEmitter.cpp',
                     'src/sensors/BeamSensor.cpp', 'src/rules/LaserTripRule.cpp') },
        @{ Source = 'test/luciana/test_laser_trip.cpp'; NoHardware = $true;
           Includes = @('-I', 'test/luciana/laser_stubs', '-I', 'test/luciana/alarm_stubs');
           Extra = @('src/app/SmartObject.cpp', 'src/settings/OperatingMode.cpp',
                     'src/settings/IntSetting.cpp', 'src/rules/LaserTripRule.cpp') },
        @{ Source = 'test/alejandro/test_wifi_usb.cpp'; NoHardware = $true;
           Includes = @('-I', 'test/alejandro/wifi_stubs'); Extra = @('src/net/WifiPortal.cpp') },
        @{ Source = 'test/alejandro/test_portal.cpp'; NoHardware = $true;
           Extra = @('src/input/HoldButton.cpp') }
    )
    foreach ($case in $tests) {
        $binaryPath = [IO.Path]::ChangeExtension($case.Source, '.exe')
        $caseHardware = if ($case.NoHardware) { @() } else { $hardwareSources }
        & g++ @($case.Includes) @commonArgs $case.Source @caseHardware @($case.Extra) -o $binaryPath
        if ($LASTEXITCODE -ne 0) { throw "No compilo $($case.Source)" }
        & (Join-Path $projectPath $binaryPath)
        if ($LASTEXITCODE -ne 0) { throw "Fallo $($case.Source)" }
    }
} finally {
    Pop-Location
}
