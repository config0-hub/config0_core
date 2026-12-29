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

    # Required parameters
    workflow.parse.add_required(key="vars_set_name")

    # Human decision 2026-09-12 (run williaumwu_gvrrsw, run_definition envsql-track):
    # "It doesn't mean that it's a necessary requirement, but we're going to
    # force it as a requirement. We're going to be very opinionated about
    # this because we don't want users making this mistake. It's very
    # detrimental if it can't find or query variable sets to actually
    # resolve into actual variables to be used in workflows."
    # labels_hash is therefore required, with no default: a vars_set row
    # written with no labels can never be found by any selector, so it can
    # never resolve into variables for a workflow.
    workflow.parse.add_required(key="labels_hash")

    # Optional parameters with defaults
    workflow.parse.add_optional(key="env_vars_hash", default='null')
    workflow.parse.add_optional(key="arguments_hash", default='null')
    workflow.parse.add_optional(key="evaluate", default='null')

    # Initialize Variables in workflow
    workflow.init_variables()

    workflow.set_variable("_labels", {})
    workflow.set_variable("_arguments", {})

    resource = {
        'name': workflow.vars_set_name,
        'label': workflow.vars_set_name,
        'values': {}
    }

    if workflow.get_attr("env_vars_hash"):
        resource["values"]["env_vars"] = workflow.deserialize(workflow.env_vars_hash, json=True)

    workflow.set_variable("_labels",
                          workflow.deserialize(workflow.labels_hash, json=True))

    if not workflow._labels:
        raise Exception(
            f'vars_set "{workflow.vars_set_name}" must carry labels: '
            'a selector queries vars_set rows by label, so a vars_set with '
            'no labels can never be found and can never resolve into '
            'variables for a workflow.'
        )

    resource["values"]["labels"] = workflow._labels

    if workflow.get_attr("arguments_hash"):
        workflow.set_variable("_arguments",
                              workflow.deserialize(workflow.arguments_hash, json=True))
        resource["values"]["arguments"] = workflow._arguments

    if workflow.get_attr("_arguments") and workflow.get_attr("evaluate"):
        arguments = workflow.get_resolved_args(workflow._arguments,
                                               strict=True)
        for _key, _value in arguments.items():
            resource["values"]["arguments"][_key] = _value

    workflow.record_vars_set(values=resource,
                             labels=workflow._labels)
    description = f'added a variable set name {workflow.vars_set_name}'

    workflow.add_external_cmd(cmd="sleep 1",
                              order_type="empty_stack::shellout",
                              human_description=description,
                              display=True,
                              role="external/cli/execute")

    return workflow.get_results()
