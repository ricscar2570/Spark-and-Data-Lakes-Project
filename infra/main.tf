terraform {
  required_version = ">= 1.10.0, < 2.0.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.100.0"
    }
  }
}
provider "aws" {
  region = "eu-west-1"
}
variable "prefix" {
  type    = string
  default = "stedi-example"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,30}$", var.prefix))
    error_message = "Use a short lowercase bucket prefix."
  }
}
resource "aws_s3_bucket" "zone" {
  for_each      = toset(["landing", "research", "audit"])
  bucket_prefix = "${var.prefix}-${each.key}-"
  force_destroy = false
  tags          = { DataZone = each.key }
}
resource "aws_s3_bucket_public_access_block" "private" {
  for_each                = aws_s3_bucket.zone
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "encrypted" {
  for_each = aws_s3_bucket.zone
  bucket   = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
