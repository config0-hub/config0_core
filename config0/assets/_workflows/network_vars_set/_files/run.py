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
    # Required parameters
    vars_set_name = wf.required("vars_set_name")

    # Human decision 2026-09-12 (run williaumwu_gvrrsw, run_definition envsql-track):
    # "It doesn't mean that it's a necessary requirement, but we're going to
    # force it as a requirement. We're going to be very opinionated about
    # this because we don't want users making this mistake. It's very
    # detrimental if it can't find or query variable sets to actually
    # resolve into actual variables to be used in workflows."
    # labels_hash is therefore required, with no default: a vars_set row
    # written with no labels can never be found by any selector, so it can
    # never resolve into variables for a workflow.
    labels_hash = wf.required("labels_hash")

    # Optional parameters with defaults
    env_vars_hash = wf.optional("env_vars_hash", default='null')
    arguments_hash = wf.optional("arguments_hash", default='null')
    wf.optional("evaluate", default='null')

    wf.vars._labels = {}
    wf.vars._arguments = {}

    resource = {
        'name': vars_set_name,
        'label': vars_set_name,
        'values': {}
    }

    if wf.get_attr("env_vars_hash"):
        resource["values"]["env_vars"] = wf.deserialize(env_vars_hash, json=True)

    wf.vars._labels = wf.deserialize(labels_hash, json=True)

    if not wf.vars._labels:
        raise Exception(
            f'vars_set "{vars_set_name}" must carry labels: '
            'a selector queries vars_set rows by label, so a vars_set with '
            'no labels can never be found and can never resolve into '
            'variables for a workflow.'
        )

    resource["values"]["labels"] = wf.vars._labels

    if wf.get_attr("arguments_hash"):
        wf.vars._arguments = wf.deserialize(arguments_hash, json=True)
        resource["values"]["arguments"] = wf.vars._arguments

    if wf.get_attr("_arguments") and wf.get_attr("evaluate"):
        arguments = wf.get_resolved_args(wf.vars._arguments, strict=True)
        for _key, _value in arguments.items():
            resource["values"]["arguments"][_key] = _value

    wf.record_vars_set(values=resource, labels=wf.vars._labels)
    description = f'added a variable set name {vars_set_name}'

    wf.add_external_cmd(cmd="sleep 1",
                        order_type="empty_stack::shellout",
                        human_description=description,
                        display=True,
                        role="external/cli/execute")
