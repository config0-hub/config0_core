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

def run(workflowargs):

    workflow = newWorkflow(workflowargs)

    # Add required arguments
    workflow.parse.add_required(key="parallel_ids", default="null")
    workflow.parse.add_required(key="sequential_ids", default="null")
    workflow.parse.add_optional(key="parallel_overide", default="null")

    # Initialize Variables in workflow
    workflow.init_variables()

    # Do parallel schedule deletes
    if workflow.get_attr("parallel_ids") and not isinstance(workflow.parallel_ids, list):
        workflow.parallel_ids = [workflow.parallel_ids]

    if workflow.get_attr("sequential_ids") and not isinstance(workflow.sequential_ids, list):
        workflow.sequential_ids = [workflow.sequential_ids]

    all_schedule_ids = []

    if workflow.get_attr("parallel_ids"):
        all_schedule_ids.extend(workflow.parallel_ids)

    if workflow.get_attr("sequential_ids"):
        all_schedule_ids.extend(workflow.sequential_ids)

    workflow.set_parallel()

    # parallel overide set True
    if workflow.get_attr("parallel_overide") and all_schedule_ids:
        workflow.logger.debug("Executing delete schedule_ids in parallel")
        for _num, parallel_id in enumerate(all_schedule_ids):
            workflow.remove_schedule(parallel_id)
        return workflow.get_results()

    # Delete parallel schedules
    if workflow.get_attr("parallel_ids"):
        for _num, parallel_id in enumerate(workflow.parallel_ids):
            workflow.remove_schedule(parallel_id)

    # Delete sequential ids
    if not workflow.get_attr("sequential_ids"):
        return workflow.get_results()

    # unset_parallel() emits the check-wait::api row when parallel removals
    # were queued; with none queued there is nothing to wait for.
    workflow.unset_parallel()

    for sequential_id in workflow.sequential_ids:
        workflow.remove_schedule(sequential_id)
    return workflow.get_results()
