"""Run one AWS CloudFormation change set and record the selected outputs."""

import json

from config0_commons.util.labels import to_snake


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="stack_name", types="str")
    stack.parse.add_required(key="aws_default_region", types="str")
    stack.parse.add_required(key="template_body", types="str")
    stack.parse.add_optional(key="parameters", default="{}", types="str")
    stack.parse.add_optional(key="capabilities", default=[], types="list")
    stack.parse.add_optional(key="output_keys", default="null", types="str")
    stack.parse.add_optional(key="timeout", default=1650, types="int")
    stack.add_execgroup("config0-hub:::aws::cloudformation", "cloudformation")

    stack.init_variables()
    stack.init_execgroups()
    stack.verify_variables()

    parameters = json.loads(stack.parameters)
    if not isinstance(parameters, dict) or not all(isinstance(value, str) for value in parameters.values()):
        raise ValueError("CloudFormation parameters must be JSON mapping AWS names to strings")
    allowed = ("CAPABILITY_IAM", "CAPABILITY_NAMED_IAM", "CAPABILITY_AUTO_EXPAND")
    if not all(name in allowed for name in stack.capabilities):
        raise ValueError(f"CloudFormation capabilities must be a list of: {', '.join(allowed)}")
    outputs = stack.get_attr("output_keys")
    keys = [key.strip() for key in outputs.split(",")] if outputs else []
    if "" in keys or len({to_snake(key) for key in keys}) != len(keys):
        raise ValueError("CloudFormation output keys must be nonempty and distinct after conversion to snake case")
    stack.cloudformation.insert(
        resource_type="cloudformation_stack",
        provider="aws",
        name=stack.stack_name,
        timeout=stack.timeout,
        env_vars=json.dumps({
            "CFN_REGION": stack.aws_default_region,
            "CFN_TEMPLATE_BODY": stack.template_body,
            "CFN_PARAMETERS": json.dumps(parameters),
            "CFN_CAPABILITIES": json.dumps(stack.capabilities),
            "CFN_OUTPUT_KEYS": json.dumps(keys),
            "BUILD_TIMEOUT": str(stack.timeout),
        }),
    )
    return stack.get_results()
