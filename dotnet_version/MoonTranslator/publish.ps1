$OutputDir = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")) "translator"

if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
    Write-Host "创建目录: $OutputDir" -ForegroundColor Yellow
}

Write-Host "正在清理输出目录..." -ForegroundColor Yellow
if (Test-Path $OutputDir) {
    $keepFiles = @(
        "DEV_translation.json",
        "runtime_mods"
    )

    Get-ChildItem -Path $OutputDir | ForEach-Object {
        $shouldDelete = $true

        foreach ($keepFile in $keepFiles) {
            if ($_.Name -eq $keepFile) {
                $shouldDelete = $false
                Write-Host "保留文件: $($_.Name)" -ForegroundColor Green
                break
            }
        }

        if ($shouldDelete) {
            try {
                if ($_.PSIsContainer) {
                    Remove-Item $_.FullName -Recurse -Force -ErrorAction Stop
                    Write-Host "删除目录: $($_.Name)" -ForegroundColor Gray
                } else {
                    Remove-Item $_.FullName -Force -ErrorAction Stop
                    Write-Host "删除文件: $($_.Name)" -ForegroundColor Gray
                }
            } catch {
                Write-Host "删除失败: $($_.Name) - $_" -ForegroundColor Red
            }
        }
    }
}

Write-Host "`n正在发布项目..." -ForegroundColor Cyan
try {
    dotnet publish MoonTranslator.csproj `
        -c Release `
        -r win-x64 `
        --self-contained true `
        -p:PublishSingleFile=false `
        -p:IncludeNativeLibrariesForSelfExtract=true `
        --output $OutputDir

    if ($LASTEXITCODE -eq 0) {
        Write-Host "`n发布成功！" -ForegroundColor Green

        Write-Host "`n输出目录内容：" -ForegroundColor Cyan
        Get-ChildItem $OutputDir | Format-Table Name, Length, LastWriteTime -AutoSize

        Write-Host "`n关键文件检查：" -ForegroundColor Cyan
        $requiredFiles = @(
            "MoonTranslator.dll",
            "coreclr.dll",
            "hostfxr.dll",
            # "NewCinema-ext.ttf",
            "DEV_translation.json",
            "runtime_mods"
        )

        foreach ($file in $requiredFiles) {
            $path = Join-Path $OutputDir $file
            if (Test-Path $path) {
                Write-Host "✓ $file" -ForegroundColor Green
            } else {
                Write-Host "✗ $file (未找到)" -ForegroundColor Red
            }
        }
    } else {
        Write-Host "`n发布失败！错误代码: $LASTEXITCODE" -ForegroundColor Red
    }
} catch {
    Write-Host "`n发布过程中发生错误: $_" -ForegroundColor Red
}