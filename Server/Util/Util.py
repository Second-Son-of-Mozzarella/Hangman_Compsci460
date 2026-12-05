from datetime import *

def timestamp():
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