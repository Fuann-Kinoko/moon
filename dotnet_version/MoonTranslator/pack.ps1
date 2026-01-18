# pack.ps1

# 游戏根目录
$GameRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
# 输出文件名
$ZipName = "MoonTranslator_Patch.zip"
# 临时打包目录
$TempDir = Join-Path $PSScriptRoot "Temp_Pack_Staging"
# 最终压缩包路径
$OutputZip = Join-Path $PSScriptRoot $ZipName

# 根目录需要复制的文件清单
$RootFiles = @(
    ".doorstop_version",
    "doorstop_config.ini",
    "winhttp.dll"
)

Write-Host "==============================" -ForegroundColor Magenta
Write-Host "    Moon Translator 打包脚本    " -ForegroundColor Magenta
Write-Host "==============================" -ForegroundColor Magenta

Write-Host "`n[1/4] 清理环境..." -ForegroundColor Yellow
if (Test-Path $OutputZip) {
    Remove-Item $OutputZip -Force
    Write-Host "删除旧压缩包: $ZipName" -ForegroundColor Gray
}
if (Test-Path $TempDir) {
    Remove-Item $TempDir -Recurse -Force
    Write-Host "清理临时目录" -ForegroundColor Gray
}

New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
Write-Host "创建临时暂存区: $TempDir" -ForegroundColor Gray

Write-Host "`n[2/4] 复制根目录文件..." -ForegroundColor Yellow
foreach ($file in $RootFiles) {
    $sourcePath = Join-Path $GameRoot $file
    $destPath = Join-Path $TempDir $file

    if (Test-Path $sourcePath) {
        Copy-Item -Path $sourcePath -Destination $destPath -Force
        Write-Host "复制文件: $file" -ForegroundColor Green
    } else {
        Write-Host "警告: 找不到源文件 $sourcePath" -ForegroundColor Red
    }
}

Write-Host "`n[3/4] 复制 Translator 目录..." -ForegroundColor Yellow
$transSource = Join-Path $GameRoot "translator"
$transDest = Join-Path $TempDir "translator"

if (Test-Path $transSource) {
    try {
        Copy-Item -Path $transSource -Destination $TempDir -Recurse -Force
        Write-Host "复制目录: translator (完整)" -ForegroundColor Green

        $count = (Get-ChildItem $transDest -Recurse).Count
        Write-Host "目录包含 $count 个项目" -ForegroundColor Gray
    } catch {
        Write-Host "复制 translator 目录失败: $_" -ForegroundColor Red
        exit
    }
} else {
    Write-Host "错误: 找不到源目录 $transSource" -ForegroundColor Red
    exit
}

Write-Host "`n[4/4] 正在执行高压缩打包..." -ForegroundColor Cyan
try {
    Compress-Archive -Path "$TempDir\*" `
        -DestinationPath $OutputZip `
        -CompressionLevel Optimal `
        -Force

    if (Test-Path $OutputZip) {
        $size = (Get-Item $OutputZip).Length / 1KB
        $sizeStr = "{0:N2} KB" -f $size
        if ($size -gt 1024) {
            $sizeStr = "{0:N2} MB" -f ($size / 1024)
        }

        Write-Host "`n打包成功！" -ForegroundColor Green
        Write-Host "输出文件: $ZipName" -ForegroundColor Cyan
        Write-Host "文件大小: $sizeStr" -ForegroundColor Cyan
        Write-Host "保存路径: $OutputZip" -ForegroundColor Gray

        Write-Host "`n压缩包根目录预览：" -ForegroundColor DarkGray
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [System.IO.Compression.ZipFile]::OpenRead($OutputZip)
        $zip.Entries | Where-Object { $_.FullName -notmatch "/" } | ForEach-Object {
            Write-Host " - $($_.FullName)" -ForegroundColor DarkGray
        }
        $zip.Dispose()

    } else {
        Write-Host "`n打包失败：未生成文件。" -ForegroundColor Red
    }
} catch {
    Write-Host "`n打包过程中发生错误: $_" -ForegroundColor Red
} finally {
    if (Test-Path $TempDir) {
        Remove-Item $TempDir -Recurse -Force
        Write-Host "`n(已清理临时暂存区)" -ForegroundColor DarkGray
    }
}