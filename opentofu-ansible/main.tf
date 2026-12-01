# 1. VPC
resource "aws_vpc" "research" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "TA-Final-VPC"
    Environment = "Research"
  }
}

# 2. Public Subnet
resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.research.id
  cidr_block              = "10.20.1.0/24"
  availability_zone       = "us-east-1a"
  map_public_ip_on_launch = true

  tags = {
    Name        = "TA-Final-Public-Subnet"
    Environment = "Research"
  }
}

# 3. Internet Gateway
resource "aws_internet_gateway" "research" {
  vpc_id = aws_vpc.research.id

  tags = {
    Name        = "TA-Final-IGW"
    Environment = "Research"
  }
}

# 4. Route Table, termasuk route menuju internet
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.research.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.research.id
  }

  tags = {
    Name        = "TA-Final-Public-RT"
    Environment = "Research"
  }
}

# 5. Route Table Association
resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# 6. Security Group
resource "aws_security_group" "wordpress" {
  name        = "ta-final-wordpress-sg"
  description = "Security group untuk penelitian WordPress"
  vpc_id      = aws_vpc.research.id

  ingress {
    description = "SSH dari IP peneliti"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP WordPress"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name        = "TA-Final-WordPress-SG"
    Environment = "Research"
  }
}

# 7. EC2 Instance
resource "aws_instance" "wordpress" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  key_name                    = var.key_name
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.wordpress.id]
  associate_public_ip_address = true

  tags = {
    Name        = "TA-Final-WordPress"
    Environment = "Research"
  }
}
