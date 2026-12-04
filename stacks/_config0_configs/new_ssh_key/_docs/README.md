# SSH Key Management

## Description
This stack creates an EC2 SSH key pair through the `aws::ssh_key_pair` Terraform execgroup. AWS keeps the private half in SSM Parameter Store at `/ec2/keypair/<key_pair_id>`. The `ssh_key_pair` resource row records `key_name`, `key_pair_id`, `public_key` and `private_key_ssm_path`, the parameter's name. No Config0 state, order or resource row holds the private half. Removing the resource deletes the key pair and its SSM parameter.

The explicit `clobber` option first tears down the matching recorded key pair in the target AWS account and region through `config0_core::delete_resource`, then creates its replacement. More than one matching resource row is an error. Worker-owned key verbs remain retired.

## Variables

### Required
| Name | Description | Default |
|------|-------------|---------|
| key_name or name | SSH key identifier for resource access | &nbsp; |

### Optional
| Name | Description | Default |
|------|-------------|---------|
| name | Configuration for name | null |
| key_name | SSH key identifier for resource access | null |
| schedule_id | config0 builtin - id of schedule associated with a stack/workflow | null |
| run_id | config0 builtin - id of a run for the instance of a stack/workflow | null |
| job_instance_id | config0 builtin - id of a job instance of a job in a schedule | null |
| job_id | config0 builtin - id of job in a schedule | null |
| clobber | Delete the matching recorded pair before creating its replacement | null |
| aws_default_region | AWS region for the key pair and its private SSM parameter | ap-northeast-1 |

## Dependencies

### Substacks
- `config0-hub:::config0_core::tf_executor`
- `config0-hub:::config0_core::delete_resource`

### Scripts
None

### Execgroups
- `config0-hub:::aws::ssh_key_pair`

## License
<pre>
Copyright (C) 2025 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
</pre>