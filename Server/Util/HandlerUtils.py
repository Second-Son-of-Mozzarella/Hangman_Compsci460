import random, json


from Server.Const.Server import *
from Server.Log.Logger import log




"""

"""




# MAIN SERVER LOGIC FUNCS

"""

"""
def formatClientResponse(code, body = {}):
    bodyStr = json.dumps(body)
    bodySize = len(bodyStr.encode("utf-8"))
    return f"Size:{bodySize}\tCode:{code}\n{bodyStr}"

"""

"""
def usernameValid(name, minLen = DEFAULT_USERNAME_MIN_LENGTH, maxLen = DEFAULT_USERNAME_MAX_LENGTH):
    return True
    # usernameLen = len(name)
    # if usernameLen >= minLen and usernameLen <= maxLen:
    #     return True
    # else:
    #     return False

"""

"""
def _get_type_str(ent):
    return type(ent).__name__

R_IS_VALID = "IsValid"
R_MESSAGE = "Message"
R_VAL_TYPE_ARR = "ValueTypeErrs"
R_MISSING_KEY_ARR = "MissingKeys"
R_ERROR_CODE = "ErrorCode"
R_VALID_KEYS = "ValidKeys"
def validateClientRequestBody(action, body, resp=None, parent=None, expectedBody=None):
    log(f"Validating request body for action {action}")

    # check for parent and response initialization
    if parent is None:
        parent = []
    if resp == None:
        resp = {
                R_VALID_KEYS: [],
                R_VAL_TYPE_ARR: [],
                R_MISSING_KEY_ARR: [],
                R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA            }

    log(f"validating request body: {body}", LOG_DEBUG)

    # get expected body for the action if not provided
    if expectedBody is None:
        expectedBody = REQ_EXPECTED_BODY[action]

    log(f"Expected body for action {action}: {expectedBody}", LOG_DEBUG)
    log(f"\n\nExpected body for action {action}: {json.dumps(expectedBody, indent=4)}")
    log(f"\n expected body keys: {list(expectedBody.keys())}")

    # loop through expected body keys
    for key in expectedBody:
        # get the expected value for the current key
        val = expectedBody[key]
        log(f"\n\nchecking key ({key}) in body: {body}\n`")
        log(f"Parent: {parent}")
        log(f"\n\tKey: {key}, \n\tValue: {val}, \n\tAction: {action}\n\tBody: {body}")
        
        # get the children for the current key
        children = val["Children"]
        log(f"children type: {type(children)}")
        
        # check if the current key has children and validate them recursively
        if len(children) > 0:
            # children found
            log(f"Key ({key}) has children: {json.dumps(children, indent=4)}")

            # if the key is present in the body, validate its children recursively
            if key in body:
                resp = validateClientRequestBody(
                    action, body[key], resp, parent + [key], expectedBody=children
                )

            # if the key is not present and is required, add it to the missing key array
            elif not val["Optional"]:
                resp[R_MISSING_KEY_ARR].append({
                    "Key": key,
                    "Parents": parent.copy()
                })

            # return the response after handling children
            return resp
        else:
            # no children found, proceed to validate the current key
            log(f"\nChildren for expected body key {key}: {json.dumps(children, indent=4)}")
            
            # save expected body info
            isOptional   = val["Optional"]
            expectedType = val["Type"]
            
            log(f"Key ({key}) is optional: {isOptional}, expected type: {expectedType}")
            log(f"Body: {body}")

            # check if the key is missing from the body
            if key not in body:
                if isOptional:
                    # if the key is optional, skip validation
                    log(f"optional key ({key}) not found")
                else:
                    # if the key is required, add it to the missing key array
                    log(f"required key ({key}) missing in body", LOG_WARN)
                    resp[R_MISSING_KEY_ARR].append({
                        "Key": key,
                        "Parents": parent.copy()
                    })
                # skip to the next key after handling a missing key
                continue
            
            log(f"Key ({key}) found in body: {body}")

            # get the expected value type for key
            v_type = _get_type_str(body[key])
            log(f"Value type for key ({key}): {v_type}, expected type: {expectedType}")

            # validate the value type for key
            if expectedType == TYPE_STR_INT:
                # if the expected type is integer, try to convert the value to integer
                try:
                    body[key] = int(body[key])
                    validType = _get_type_str(body[key]) == expectedType
                except (TypeError, ValueError):
                    log(f"Failed to convert value for key ({key}) to integer", LOG_WARN)
                    resp[R_VAL_TYPE_ARR].append({
                        "Key": key,
                        "Val": {
                            "Input": body[key],
                            "Type": {
                                "Expected": expectedType,
                                "Actual": v_type
                            }
                        },
                        "Parents": parent.copy()
                    })
                    continue
            else:
                # default to string
                validType = v_type == expectedType

            # check if value type is valid
            if validType:
                # is valid
                log(f"key ({key}) has correct value type of {expectedType}")

                # add valid key to response
                validKey = {
                    "Key": key,
                    "Val": {
                        "Input": body[key],
                        "Type": v_type
                    },
                    "Parents": parent.copy(),
                    "Optional": isOptional
                }
                
                # check if valid key is already in response
                if validKey in resp[R_VALID_KEYS]:
                    # skip if valid key is already in response
                    log(f"key ({validKey}) already in valid keys ({resp[R_VALID_KEYS],
                        LOG_WARN})")
                    continue
                else:
                    # add valid key to response
                    resp[R_VALID_KEYS].append(validKey)
                    log(f"\nadding valid key: {json.dumps(validKey, indent=4)}")
            else:
                # is invalid
                log(f"key ({key}) has incorrect value type of {v_type}, given value: {body[key]}, value type: {v_type}")
                
                resp[R_VAL_TYPE_ARR].append({
                    "Key": key,
                    "Val": {
                        "Input": val,
                        "Type": {
                            "Expected": expectedType,
                            "Actual": v_type
                        }
                    },
                    "Parents": parent.copy()
                })


    # check if there are any missing keys or invalid value types
    missingKeyLen = len(resp[R_MISSING_KEY_ARR])
    valTypeLen = len(resp[R_VAL_TYPE_ARR])
    isValid = missingKeyLen == 0 and valTypeLen == 0
    if isValid:
        log(f"Request is valid: {isValid}")
    else:
        log(f"Request is invalid > Missing key count: {missingKeyLen}, value type count: {valTypeLen}",
             LOG_WARN)
    log(f"Request validation result: {json.dumps(resp, indent=4)}")
        
    return resp






