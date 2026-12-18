$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Step {
    $program, $params = $args
    & $program @params
    if ($LASTEXITCODE) { throw "$program failed" }
}
Invoke-Step docker build -t study:1 .
if ((k3d cluster list -o json | ConvertFrom-Json).name -notcontains 'study') {
    Invoke-Step k3d cluster create study --kubeconfig-update-default=false --kubeconfig-switch-context=false --wait
}
$env:KUBECONFIG = (k3d kubeconfig write study)
if ((kubectl config current-context) -ne 'k3d-study') { throw 'Unexpected context' }
$url = kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'
Invoke-Step kubectl config set-cluster k3d-study --server ($url -replace 'host.docker.internal','127.0.0.1')
Invoke-Step k3d image import study:1 -c study
Invoke-Step helm repo add cnpg https://cloudnative-pg.github.io/charts --force-update
Invoke-Step helm repo update cnpg
Invoke-Step helm upgrade --install cnpg cnpg/cloudnative-pg -n cnpg-system --create-namespace --wait
Invoke-Step helm upgrade --install study ./chart -n study --create-namespace --wait --timeout 12m
Invoke-Step kubectl -n study get pods,clusters.postgresql.cnpg.io
Invoke-Step kubectl -n study port-forward svc/study 18081:80
