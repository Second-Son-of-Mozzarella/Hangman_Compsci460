from datetime import *
from Server.Const.Server import *
from pathlib import Path
from Server.Const.Const import *

LOG_OUTPUT_DIR = Path(__file__).resolve().parent / LOG_FILE_FOLDER
RECENT_LOG_URL = LOG_OUTPUT_DIR / f"{FILE_RECENT_LOG}{LOG_FILE_EXT}"


previousFileName   = []
previousLineNumber = []
prevLog = []
logCounter = 0
ignored = []

def _get_timestamp():
    try:
        # Get current date and time
        now = datetime.now()
        
        # Format as MM/DD/YYYY:HH:MM:SS
        dateSpacer = "-"
        timeSpacer = "_"
        timestamp = now.strftime(f"%m{dateSpacer}%d{dateSpacer}%Y{timeSpacer}%H{timeSpacer}%M{timeSpacer}%S")
        return timestamp
    except Exception as e:
        # Handle unexpected errors
        print(f"Error generating timestamp: {e}")
        return None

def _write_to_log_file(msg):
    with open(RECENT_LOG_URL, 'a') as f:
        f.write(f"{msg}\n")
    prevLog.append(msg)

def _archive_recent_log():
    print("archiving recent log...")
    
    src = Path(RECENT_LOG_URL)
    dst = LOG_OUTPUT_DIR / FILE_OLD_LOG_FOLDER / f"{_get_timestamp()}__old.log"
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"archiving log file:\nsource:\t{src}\ndest:\t{dst}")

    with open(dst, "a") as newFile, open(src, "r") as oldFile:
        for line in oldFile:
            newFile.write(line)

    print("old log file archived")

def __init__():
    print("initializing logger...")

    LOG_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("checking for recent log...")
    recentLog = Path(RECENT_LOG_URL)
    if recentLog.is_file():
        print("recent log found")
        _archive_recent_log()

    print("reseting recent log...")
    # clear file and set header
    header = f'\n{'='*75}\n\t\t\t\t\t\t{_get_timestamp()}\t\t\t\n{'='*75}\n'
    with open(RECENT_LOG_URL, 'w') as file:
        file.write(header)

    print("logger ready")

def _log_expanded_head(logLevel):

    if logLevel == LOG_WARN:
        return "[WARN]"
    elif logLevel == LOG_ERROR:
        return "[ERROR]"
    elif logLevel == LOG_CRITICAL:
        return "[CRITICAL]"

    return "[INFO]"


def _log_simple(msg, logLevel=None, logFile=True):
    colLimit = 80

    prepend = _log_expanded_head(logLevel)
    logHeadSize = 20
    header = f"[{logCounter}]{prepend}:  > "

    h_len = len(header)
    s_len = (logHeadSize - h_len)
    if s_len > 0:
        header = f"{' '*s_len}{header}"

    logMsg = f"{header}{msg}"
    print(logMsg)
    if logFile:
        _write_to_log_file(logMsg)

def _log_expanded(msg):
    print(msg)

def log(msg, logSeverity=LOG_DEBUG, threadId=None, addr=None, severityIgnore=[], ignoreSpecial=True, limit=100, logFile=True, trueLog=True):
    global previousFileName, previousLineNumber, logCounter, ignored
    logCounter += 1

    if trueLog:
        with open(LOG_OUTPUT_DIR / "raw.log", 'a') as f:
            f.write(f"{msg}\n")

    if limit != None and len(msg) > limit:
        ignored.append(msg)
        _log_simple(f" <<\tignoring log #{len(ignored)}\ttoo long\t>>")
        return

    if ignoreSpecial:
        msg = repr(msg)

    if LOG_FLAG_SIMPLE_DEBUG:
        _log_simple(msg, logSeverity)
    else:
        _log_expanded(msg)
