import json

from Server.Util.HandlerUtils import (
    validateClientRequestBody,
    R_ERROR_CODE,
    R_IS_VALID,
    R_MESSAGE,
    R_MISSING_KEY_ARR,
    R_VAL_TYPE_ARR,
    R_VALID_KEYS
)
from Server.Const.Server import *



test = [
#################
{ # check for valid body
        "Action": MAIN_MENU_CREATE_GAME,
        "Body": {
            "Mode": GAME_MODE_VS,
            "Settings": {
                "MaxPlayers": 3
            }
        },
        "Expected": {
            R_VALID_KEYS: [
                {
                    "Key": "Mode",
                    "Val": {
                        "Input": GAME_MODE_VS,
                        "Type": TYPE_STR_INT
                    },
                    "Parents": [],
                    "Optional": False
                },
                {
                    "Key": "MaxPlayers",
                    "Val": {
                        "Input": 3,
                        "Type": TYPE_STR_INT
                    },
                    "Parents": [
                        "Settings"
                    ],
                    "Optional": True
                }
            ], 
            R_VAL_TYPE_ARR: [],
            R_MISSING_KEY_ARR: [],
            R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA
        }
},
#################
{ # check for missing optional key
    "Action": MAIN_MENU_CREATE_GAME,
    "Body": {
        "Mode": GAME_MODE_VS,
    },
    "Expected": {
        R_VALID_KEYS: [
            {
                "Key": "Mode",
                "Val": {
                    "Input": GAME_MODE_VS,
                    "Type": TYPE_STR_INT
                },
                "Parents": [],
                "Optional": False
            }
        ], 
        R_VAL_TYPE_ARR: [],
        R_MISSING_KEY_ARR: [],
        R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA    }
},
#################
{ # check for missing required key
    "Action": MAIN_MENU_CREATE_GAME,
    "Body": {},
    "Expected": {
        R_VALID_KEYS: [], 
        R_VAL_TYPE_ARR: [],
        R_MISSING_KEY_ARR: [
            {
                "Key": "Mode",
                "Parents": []
            }
        ],
        R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA    }
},
#################
{ # main menu - join game
    "Action": MAIN_MENU_JOIN_GAME,
    "Body": {
        "Code": "ABC123"
    },
    "Expected": {
        R_VALID_KEYS: [
            {
                "Key": "Code",
                "Val": {
                    "Input": "ABC123",
                    "Type": TYPE_STR_STR
                },
                "Parents": [],
                "Optional": False
            }
        ],
        R_VAL_TYPE_ARR: [],
        R_MISSING_KEY_ARR: [],
        R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA,    }
}
]


def printResult(action, result, expected, title="TEST"):
    print(f"\nTest: {title}")
    print("="*50)
    print(f"Action: {json.dumps(action, indent=4)}")
    print('-'*25)
    print(f"Result: {json.dumps(result, indent=4)}")
    print('-'*25)
    print(f"Expected: {json.dumps(expected, indent=4)}")
    print('-'*25)
    print(f"Match: {result == expected}")
    print("="*50)

t_pass = 0
t_fail = 0
for t in test: 
    action = t["Action"]
    print(f"Testing action: {action}")
    body = t["Body"]
    expected = t["Expected"]
    result = validateClientRequestBody(action, body)
    if result == expected:
        t_pass += 1
    else:
        t_fail += 1
    print(f"Total Pass: {t_pass}, Total Fail: {t_fail}")
    printResult(action, result, expected)

print(f"Final Result: Total Pass: {t_pass}, Total Fail: {t_fail}")


