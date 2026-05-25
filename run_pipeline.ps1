param(
    [Parameter(Mandatory=$true)]
    [string]$ProjectId
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$ideaConfig = "idea_config.$ProjectId.json"
$surveyConfig = "literature_survey_config.$ProjectId.json"
$structureConfig = "paper_structure_config.$ProjectId.json"
$combinerConfig = "idea_combiner_config.$ProjectId.json"
$runDir = "runs\$ProjectId"

Write-Host "Checking setup..."
python tools\check_setup.py

Write-Host "Running idea_factory..."
python tools\idea_factory.py $ideaConfig

Write-Host "Validating idea run..."
python tools\validate_idea_run.py $runDir

Write-Host "Running literature_survey..."
python tools\literature_survey.py $surveyConfig

Write-Host "Running paper_structure..."
python tools\paper_structure.py $structureConfig

Write-Host "Running idea_combiner..."
python tools\idea_combiner.py $combinerConfig

Write-Host "Done. Review generated artifacts and keep all candidates as Stage 0 until formal G1 novelty validation."
