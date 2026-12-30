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
    """Pause for debugging within one single-phase order, without creating a VM."""
    ttl = wf.required("ttl", default="300")

    cmd = f'sleep {ttl}'

    wf.add_external_cmd(cmd=cmd,
                        order_type="sleep::shellout",
                        human_description=f"Pause for debugging for {ttl} seconds",
                        timeout=int(ttl) + 60,
                        display=True,
                        role="external/cli/execute")
