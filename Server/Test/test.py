from Server.Const.Server import *

expected = {"key_1":TYPE_STR_INT, "key_2":TYPE_STR_BOOL, "key_3":TYPE_STR_STR}
sample   = {"key_1":0,            "key_2":True,          "key_3":TYPE_STR_STR}
result = {
    key: type(val).__name__
    for key, val in sample.items()
}

print(f"sample: {sample}\nexpected: {expected}\nresult: {result}\nPass/Fail : {'Pass' if expected==result else 'Fail'}")