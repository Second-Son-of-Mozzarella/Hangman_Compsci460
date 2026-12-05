
# from ClientHandle.HandlerThink import threadId, addr

from Server.Const.Server import *
from Server.Const.Shared import *
from Server.Log.Logger import log
from Server.Util.HandlerUtils import usernameValid, formatClientResponse

import Server.Util.RequestUtil as RequestUtil
from Server.DatabaseServerice import Services


def _add_user(username):
    return Services.Users.save(username)

def username(client, threadId, addr):
    # get username / login
    maxAttempts = DEFAULT_USERNAME_MAX_ATTEMPTS
    attempts = 0
    log(f"waiting for username input request", LOG_DEBUG, threadId, addr)
    while True:
        request = client.wait_for_request()
        if not request:
            return None

        parsedRequest = RequestUtil.parse(request)
        action = parsedRequest["Header"]["Action"]
        body = parsedRequest["Body"]
        code, msg = RequestUtil.validate(
            parsedRequest["Header"]["Size"],
            REQ_TYPE_LOGIN,
            action,
            body,
            CLIENT_STATE_LOGIN
        )

        log(f"username response code: {code}")
        # ok response
        if code == RESP_OK_GENERIC:
            log(f"response valid")
            bodyInfo = RequestUtil.validate_body(action, body)
            bodyValid = (len(bodyInfo[R_MISSING_KEY_ARR]) == 0) and (len(bodyInfo[R_VAL_TYPE_ARR]) == 0)
            if not bodyValid:
                log(f"body invalid",
                    LOG_WARN)
                code = RES_ERR_BODY_IMPROPER_DATA
                client.send_response(RequestUtil.format(
                    code, {"Message": RequestUtil.get_err_msg(code)}
                ))
                continue

            attempts += 1
            name = body["Username"]
            if attempts > maxAttempts:
                log(f"client {addr} reached max attemps for username creation/login", logSeverity=LOG_ERROR, threadId=threadId, addr=addr)
                response = formatClientResponse(RES_ERR_USERNAME_MAX_ATTEMPTS)
                client.send_response(response)
                client.set_curr_state(CLIENT_STATE_LOGIN)
                return client
            elif usernameValid(name):
                _add_user(name)
                log(f"client {addr} succefully created username/logged in with {attempts}/{maxAttempts} attemps", threadId=threadId, addr=addr)
                response = formatClientResponse(code, {"Username": name})
                client.send_response(response)
                client.set_curr_state(CLIENT_STATE_MAIN_MENU)
                client.set_username(name)
                return client
            else:
                log(f"client {addr} gave invalid username:{name}", logSeverity=LOG_WARN, threadId=threadId, addr=addr)
                client.send_response(formatClientResponse(RES_ERR_USERNAME_CREATE))
        # not ok response
        else:
            client.send_response(formatClientResponse(code))

        
