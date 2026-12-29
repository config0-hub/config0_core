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
    """Pause for debugging within one single-phase order, without creating a VM."""
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="ttl", default="300")

    # Initialize Variables in workflow
    workflow.init_variables()

    cmd = f'sleep {workflow.ttl}'

    workflow.add_external_cmd(cmd=cmd,
                              order_type="sleep::shellout",
                              human_description=f"Pause for debugging for {workflow.ttl} seconds",
                              timeout=int(workflow.ttl) + 60,
                              display=True,
                              role="external/cli/execute")

    return workflow.get_results()
