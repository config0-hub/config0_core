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
    """Process workflow arguments and return results."""
    #####################################
    workflow = newWorkflow(workflowargs)
    #####################################

    workflow.parse.add_required(key="run_id")
    workflow.parse.add_required(key="data")
    workflow.parse.add_required(key="mkey", default="default")

    # Initialize Variables in workflow
    workflow.init_variables()

    inputargs = {
        "run_id": workflow.run_id,
        "data": workflow.data,
        "mkey": workflow.mkey
    }

    workflow.run_store.set("run_id", inputargs["run_id"])
    workflow.run_store.set("data", inputargs["data"])
    workflow.run_store.set("mkey", inputargs["mkey"])

    return workflow.get_results()
