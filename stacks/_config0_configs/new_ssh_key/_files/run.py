"""
# Copyright (C) 2025 Gary Leong <gary@config0.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

import os

from config0_publisher.terraform import TFConstructor


def run(stackargs):
    """Declare an EC2 key pair whose private half stays in AWS SSM.

    Explicit clobber tears down the recorded pair in this account and region
    before creating its replacement. No worker key verb handles key material.
    """
    stack = newStack(stackargs)
    stack.archive.run_timeout = 900

    stack.parse.add_optional(key="name", default="null")
    stack.parse.add_optional(key="key_name", default="null",
                             tags="tfvar,db", types="str")
    stack.parse.add_optional(key="schedule_id", default="null")
    stack.parse.add_optional(key="run_id", default="null")
    stack.parse.add_optional(key="job_instance_id", default="null")
    stack.parse.add_optional(key="job_id", default="null")
    stack.parse.add_optional(key="clobber", default="null", types="bool,null")
    stack.parse.add_optional(key="aws_default_region", default="ap-northeast-1",
                             tags="tfvar,db,resource,tf_exec_env", types="str")

    stack.add_execgroup("config0-hub:::aws::ssh_key_pair", "tf_execgroup")
    stack.add_substack("config0-hub:::config0_core::tf_executor")
    stack.add_substack("config0-hub:::config0_core::delete_resource")

    stack.init_variables()
    stack.init_execgroups()
    stack.init_substacks()

    if not stack.get_attr("key_name") and stack.get_attr("name"):
        stack.set_variable("key_name", stack.name, tags="tfvar,db", types="str")

    if not stack.get_attr("key_name"):
        raise ValueError("key_name or name variable has to be set")

    if stack.get_attr("clobber"):
        rows = stack.get_resource(
            name=stack.key_name, resource_type="ssh_key_pair", provider="aws",
            match={"aws_account_id": os.environ["TARGET_AWS_ACCOUNT"],
                   "aws_default_region": stack.aws_default_region},
            overlay_tfstate=False,
        )
        if len(rows) > 1:
            raise ValueError(f"expected at most one ssh_key_pair named "
                             f"{stack.key_name}, found {len(rows)}")
        if rows:
            stack.delete_resource.insert(
                display=True, arguments={"db_id": rows[0]["_id"], "must_exists": True},
                human_description=f"Delete SSH key {stack.key_name} before replacement",
            )

    # EC2 generates the pair and owns its private SSM parameter. The resource
    # row names that parameter, never the private half. EB-0002's worker verbs
    # stay retired; this is the normal stack resource workflow.
    tf = TFConstructor(stack=stack,
                       provider="aws",
                       execgroup_name=stack.tf_execgroup.name,
                       tf_runtime="tofu:1.13.11",
                       resource_name=stack.key_name,
                       resource_type="ssh_key_pair")
    tf.include(keys=["key_name", "key_pair_id", "public_key", "private_key_ssm_path"])
    stack.tf_executor.insert(display=True, **tf.get())

    return stack.get_results()
