$ErrorActionPreference = 'Stop'
$env:KUBECONFIG = "$HOME/.config/k3d/kubeconfig-study.yaml"
if ((kubectl config current-context) -ne 'k3d-study') { throw 'Expected k3d-study' }
kubectl -n study get pods,clusters.postgresql.cnpg.io
$pods = (kubectl -n study get pods -l app=study -o json | ConvertFrom-Json).items.metadata.name
if ($pods.Count -lt 2) { throw 'Need two application pods' }
$write = kubectl -n study exec $pods[0] -- python -c "import urllib.request as u;print(u.urlopen('http://127.0.0.1:8000/session',data=b'').read().decode())"
$read = kubectl -n study exec $pods[1] -- python -c "import urllib.request as u;print(u.urlopen('http://127.0.0.1:8000/').read().decode())"
Write-Output $write,$read
if (!$write -or !$read -or ($write | ConvertFrom-Json).sessions -ne ($read | ConvertFrom-Json).sessions) { throw 'Counter mismatch' }
$primary = kubectl -n study get cluster.postgresql.cnpg.io study-db -o jsonpath='{.status.currentPrimary}'
$replica = kubectl -n study exec $primary -c postgres -- psql -Atc "select application_name from pg_stat_replication where state='streaming' limit 1"
if (!$replica) { throw 'No streaming replica' }
Write-Host "Primary $primary -> $replica (streaming)"
kubectl -n study exec $replica -c postgres -- psql -d study -c 'select pg_is_in_recovery(),n from progress'
if ($LASTEXITCODE) { throw 'Replica read failed' }
