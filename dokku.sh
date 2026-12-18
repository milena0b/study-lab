#!/usr/bin/env bash
# Run as ubuntu inside a fresh course VM, after demonstrating nginx.
set -euo pipefail
cd "$HOME"
wget -O bootstrap.sh https://dokku.com/install/v0.38.34/bootstrap.sh
sudo DOKKU_TAG=v0.38.34 bash bootstrap.sh
sudo dokku apps:create study
sudo dokku domains:disable study
sudo dokku ports:set study http:18082:8000
sudo dokku git:set study deploy-branch main
install -d -m 700 ~/.ssh
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub | sudo dokku ssh-keys:add gh-runner
# Register the local VM's own public host key.
awk '{print "localhost " $1 " " $2}' /etc/ssh/ssh_host_ed25519_key.pub >> ~/.ssh/known_hosts
ssh dokku@localhost version
