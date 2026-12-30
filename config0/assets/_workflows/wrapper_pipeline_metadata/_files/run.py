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
    """Store workflow arguments for later steps in the run."""
    run_id = wf.required("run_id")
    data = wf.required("data")
    mkey = wf.required("mkey", default="default")

    wf.run_store.set("run_id", run_id)
    wf.run_store.set("data", data)
    wf.run_store.set("mkey", mkey)
