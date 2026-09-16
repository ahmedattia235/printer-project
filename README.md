**************** PROJECT UNDER DEVELOPMENT ****************

This project works on creating a dashboard for printers to track it's general status using SNMP, it focuses on these funtionalities:
- Total Print Counter
- Black & White Counter
- Color Counter
- Black Toner Level
- Cyan Toner Level
- Magenta Toner Level
- Yellow Toner Level
- Printer Status
- Hardware Alerts
- Model Information
- Serial Numbe

In this project you have 3 file:
- test_snmp.py: a Python script that allows you to retrieve data from the printer, it outputs each mentioned up fonctionality's real-time status and it's OID
- app.py: The Backend: Same as test_snmp.py + it uses FastAPI to connect the Python code to a web interface
- index.html: Simple dashboard to take a look of our data in a real interface, it contains a refresh button to update you with the real-time printer's condition


To make this project run, Firstly make sure to connect your local machine with the printer (Using RJ45 cable), look for the printer ip address and it's subnet mask and set a static ip address for your pc in the same subnet as the printer, and make sure that the ping to the printer's ip works successfuly

Install Python 3.14 Compatible PySNMP :
Install the modern, active release of PySNMP:
PowerShell:
pip install pysnmp

Install FastAPI & Uvicorn
In your terminal, run:
pip install fastapi uvicorn


