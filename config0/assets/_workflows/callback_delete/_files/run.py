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

def run(wf):
    # The removal's limit, unless destroy.run_timeout in config0.yaml sets one.
    wf.run_timeout = 5100

    # Required workflow args
    parallel_ids = wf.required("parallel_ids", default="null")
    sequential_ids = wf.required("sequential_ids", default="null")
    keep_resources = wf.required("keep_resources", default="null")

    # This is parallel override to delete resources and schedules in parallel
    wf.optional("parallel", default="true")

    # Add subworkflows
    wf.add_subworkflow('config0-hub:::config0_core::delete_schedules')
    wf.add_subworkflow('config0-hub:::config0_core::delete_resources_by_time')

    for argument in ("parallel_ids", "sequential_ids"):
        if not isinstance(wf.get_attr(argument), list):
            raise TypeError(f"callback_delete: {argument} must be a list")

    # Get all the schedule_ids
    ref_schedule_ids = parallel_ids[:]
    ref_schedule_ids.extend(sequential_ids[:])

    # Delete resources
    input_values = {
        "ref_schedule_ids": ref_schedule_ids
    }

    if wf.get_attr("keep_resources"):
        input_values["keep_resources"] = keep_resources

    if wf.get_attr("parallel") not in ["None", "null", None, False, "false"]:
        input_values["parallel_overide"] = True

    inputargs = {
        "input_values": input_values
    }

    wf.workflows.delete_resources_by_time.insert(display=None, **inputargs)

    wf.wait_all()

    # Destroy the schedules
    input_values = {}

    if wf.get_attr("parallel_ids"):
        input_values["parallel_ids"] = parallel_ids

    if wf.get_attr("sequential_ids"):
        input_values["sequential_ids"] = sequential_ids

    if wf.get_attr("parallel") not in ["None", "null", None, False, "false"]:
        input_values["parallel_overide"] = True

    inputargs = {
        "input_values": input_values,
        "automation_phase": "destroying_schedules",
        "human_description": 'Delete schedules workflow'
    }

    wf.workflows.delete_schedules.insert(display=None, **inputargs)

    wf.wait_all()

    # Final order: ONE callback to the SaaS. After the resource-removal and
    # schedule-removal subtrees settle, the SaaS deletes ALL traces of the
    # run_definition on its side (Convex run_definition rows under every owner key) -
    # mirroring .original's destroy callback where the SaaS swept its own
    # tables. The chain is driven entirely by this workflow's orders.
    wf.add_run_definition_delete_callback()
