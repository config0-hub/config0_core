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

from config0_workflow_runtime.resource_record import state_pointer_key


def _is_ssm_secret(resource):
    """True for a workflow.add_secret row naming its permanent SSM parameter."""
    return (resource.get("resource_type") == "secret"
            and resource.get("ssm_path") not in (None, "", "null", "None"))


def _is_connection_pointer(resource):
    """True for the schedule->aws_account connection pointer row.

    Every order of the schedule, a secret's remove included, resolves its
    target credentials through this row, so it is deleted after every other
    row of the run.
    """
    return (resource.get("resource_type") == "reference"
            and resource.get("reference_target") == "aws_account")


def _delete(workflow, _id):
    """Insert one delete_resource subworkflow call for db_id *_id*."""
    inputargs = {
        "arguments": {"db_id": _id},
        "human_description": f"Delete resource {_id}",
    }
    workflow.delete_resource.insert(display=None, **inputargs)


def run(workflowargs):

    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 5100

    # Required workflow args: comma-separated resource db _ids
    workflow.parse.add_required(key="db_ids",
                                default="null")

    workflow.parse.add_optional(key="parallel",
                                default="true")

    # Add subworkflows
    workflow.add_subworkflow('config0-hub:::config0_core::delete_resource')

    # Initialize
    workflow.init_variables()
    workflow.init_subworkflows()

    # Get all the resource ids (strip whitespace, skip empty)
    _ids = [x.strip() for x in workflow.db_ids.split(",") if x.strip()]

    if not _ids:
        return workflow.get_results()

    # The order delete_resources_by_time uses: the infrastructure deletes, a
    # barrier, the SSM secret deletes, then the record-only deletes with the
    # schedule's connection pointer last. Infrastructure destroy reads its
    # permanent SSM parameters before their deletion. A secret's remove mints
    # its target credentials through the connection
    # pointer. Stored rows only, never the read-time overlay.
    rows = {_id: workflow.get_resource(match={"_id": _id}, overlay_tfstate=False)
            for _id in _ids}
    secret_ids = [_id for _id in _ids
                  if any(_is_ssm_secret(row) for row in rows[_id])]
    # An id with no stored row lands here; its delete finds nothing.
    record_only_ids = [_id for _id in _ids
                       if _id not in secret_ids
                       and not any(state_pointer_key(row) for row in rows[_id])]
    record_only_ids.sort(
        key=lambda _id: any(_is_connection_pointer(row) for row in rows[_id]))

    # Delete resources: one delete_resource subworkflow call per db_id
    if workflow.get_attr("parallel") not in ["None", "null", None, False, "false"]:
        workflow.set_parallel()

    for _id in _ids:
        if _id not in secret_ids and _id not in record_only_ids:
            _delete(workflow, _id)

    # The barrier covers every delete above and the orders each one emits.
    # must_complete=True drains them all; a failed one holds every delete
    # after it, so those rows stay for the retry. After the barrier the
    # deletes chain: each waits on the previous one and the orders it emits.
    if secret_ids or record_only_ids:
        workflow.wait_all(must_complete=True)
        for _id in secret_ids + record_only_ids:
            _delete(workflow, _id)

    workflow.wait_all()

    return workflow.get_results()
