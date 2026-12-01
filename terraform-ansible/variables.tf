variable "aws_region" {
  description = "AWS region untuk penelitian"
  type        = string
  default     = "us-east-1"
}

variable "ami_id" {
  description = "AMI Ubuntu Server 24.04 LTS"
  type        = string
  default     = "ami-0fa5967347d08d2df"
}

variable "instance_type" {
  description = "Tipe EC2 untuk workload penelitian"
  type        = string
  default     = "t2.micro"
}

variable "key_name" {
  description = "AWS EC2 key pair"
  type        = string
  default     = "vockey"
}

variable "ssh_allowed_cidr" {
  description = "IP publik yang diizinkan mengakses SSH"
  type        = string
}
