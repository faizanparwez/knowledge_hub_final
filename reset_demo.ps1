# Reset local runtime databases (assessments, reviews, audit history).
# Stop the FastAPI server before running this script.
# Static claims in data/structured_data/ are never modified.

$targets = @(
    "data\checkpoints\day36.sqlite",
    "data\checkpoints\day36.sqlite-shm",
    "data\checkpoints\day36.sqlite-wal",
    "data\checkpoints\day37_reviews.sqlite",
    "data\checkpoints\day37_reviews.sqlite-shm",
    "data\checkpoints\day37_reviews.sqlite-wal"
)

foreach ($file in $targets) {
    if (Test-Path $file) {
        Remove-Item $file -Force
        Write-Host "Removed $file"
    }
}

Write-Host "Demo state cleared. Restart FastAPI to recreate empty SQLite databases."
