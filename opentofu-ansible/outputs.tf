output "instance_id" {
  description = "ID EC2 untuk eksperimen"
  value       = aws_instance.wordpress.id
}

output "public_ip" {
  description = "IP publik EC2"
  value       = aws_instance.wordpress.public_ip
}

output "public_dns" {
  description = "DNS publik EC2"
  value       = aws_instance.wordpress.public_dns
}
