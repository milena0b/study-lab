terraform {
  required_version = ">= 1.5.0"
}

resource "terraform_data" "vm" {
  input = "study-lab"
  provisioner "local-exec" {
    command = "python vbox.py create"
  }
  provisioner "local-exec" {
    when    = destroy
    command = "python vbox.py stop"
  }
}

resource "terraform_data" "web" {
  triggers_replace = [terraform_data.vm.id, filesha256("nginx.yml"), filesha256("index.html"), filesha256("../dokku.sh")]
  provisioner "local-exec" {
    command = "python vbox.py web"
  }
}
