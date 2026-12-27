mock_provider "aws" {}
run "isolated_zones" {
  command = plan
  assert {
    condition     = length(aws_s3_bucket.zone) == 3 && alltrue([for b in aws_s3_bucket.zone : !b.force_destroy])
    error_message = "Separate zones and prevent forced destruction."
  }
  assert {
    condition     = length(aws_s3_bucket_public_access_block.private) == 3 && alltrue([for p in aws_s3_bucket_public_access_block.private : p.block_public_acls && p.block_public_policy && p.ignore_public_acls && p.restrict_public_buckets])
    error_message = "Block public access in every zone."
  }
  assert {
    condition     = length(aws_s3_bucket_server_side_encryption_configuration.encrypted) == 3 && alltrue([for b in aws_s3_bucket_server_side_encryption_configuration.encrypted : one(one(b.rule).apply_server_side_encryption_by_default).sse_algorithm == "AES256"])
    error_message = "Require at-rest encryption in all zones."
  }
}
run "bad_name" {
  command = plan
  variables { prefix = "A bad prefix" }
  expect_failures = [var.prefix]
}
