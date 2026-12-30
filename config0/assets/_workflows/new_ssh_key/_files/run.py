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


def run(wf):
    """Declare an EC2 key pair whose private half stays in AWS SSM.

    Explicit clobber tears down the recorded pair in this account and region
    before creating its replacement. No worker key verb handles key material.
    """
    wf.run_timeout = 900

    name = wf.optional("name", default="null")
    wf.optional("key_name", default="null", tags="tfvar,db", types="str")
    wf.optional("schedule_id", default="null")
    wf.optional("run_id", default="null")
    wf.optional("job_instance_id", default="null")
    wf.optional("job_id", default="null")
    wf.optional("clobber", default="null", types="bool,null")
    aws_default_region = wf.optional(
        "aws_default_region", default="ap-northeast-1",
        tags="tfvar,db,resource,tf_exec_env", types="str",
    )

    wf.add_execgroup("config0-hub:::aws::ssh_key_pair", "tf_execgroup")
    wf.add_subworkflow("config0-hub:::config0_core::tf_executor")
    wf.add_subworkflow("config0-hub:::config0_core::delete_resource")

    if not wf.get_attr("key_name") and wf.get_attr("name"):
        wf.set_variable("key_name", name, tags="tfvar,db", types="str")

    if not wf.get_attr("key_name"):
        raise ValueError("key_name or name variable has to be set")

    if wf.get_attr("clobber"):
        rows = wf.get_resource(
            name=wf.vars.key_name, resource_type="ssh_key_pair", provider="aws",
            match={"aws_account_id": os.environ["TARGET_AWS_ACCOUNT"],
                   "aws_default_region": aws_default_region},
            overlay_tfstate=False,
        )
        if len(rows) > 1:
            raise ValueError(f"expected at most one ssh_key_pair named "
                             f"{wf.vars.key_name}, found {len(rows)}")
        if rows:
            wf.workflows.delete_resource.insert(
                display=True, arguments={"db_id": rows[0]["_id"], "must_exists": True},
                human_description=f"Delete SSH key {wf.vars.key_name} before replacement",
            )

    # EC2 generates the pair and owns its private SSM parameter. The resource
    # row names that parameter, never the private half. EB-0002's worker verbs
    # stay retired; this is the normal workflow for recording resources.
    tf = TFConstructor(workflow=wf,
                       provider="aws",
                       execgroup_name=wf.execgroups.tf_execgroup.name,
                       tf_runtime="tofu:1.13.11",
                       resource_name=wf.vars.key_name,
                       resource_type="ssh_key_pair")
    tf.include(keys=["key_name", "key_pair_id", "public_key", "private_key_ssm_path"])
    wf.workflows.tf_executor.insert(display=True, **tf.get())
