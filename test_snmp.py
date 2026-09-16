import asyncio
import re
from pysnmp.hlapi.asyncio import (
    get_cmd, walk_cmd, SnmpEngine, CommunityData, UdpTransportTarget,
    ContextData, ObjectIdentity, ObjectType
)

PRINTER_IP = '10.17.151.102' 
COMMUNITY_STRING = 'drpublicx'

def safe_int(val):
    try:
        s = str(val).strip()
        if not s or s.startswith("b'") or s.startswith('b"'):
            return None
        return int(s)
    except (ValueError, TypeError):
        return None

async def fetch_clean_spec_requirements():
    print("==========================================================================================")
    print(f"                       RICOH IM C3000 SPECIFICATION MONITORING")
    print("==========================================================================================\n")
    
    # Store both value and OID for each output field
    spec_data = {
        "Model Information": {"val": "N/A", "oid": "1.3.6.1.2.1.25.3.2.1.3.1"},
        "Serial Number": {"val": "N/A", "oid": "1.3.6.1.2.1.43.5.1.1.17.1"},
        "Printer Status": {"val": "N/A", "oid": "1.3.6.1.2.1.25.3.2.1.5.1"},
        "Hardware Alerts": {"val": [], "oid": "1.3.6.1.2.1.25.3.5.1.2.1 / 1.3.6.1.2.1.43.16.5.1.2.1.[1-2]"},
        "Total Print Counter": {"val": "N/A", "oid": "1.3.6.1.2.1.43.10.2.1.4.1.1"},
        "Black & White Counter": {"val": "N/A", "oid": "N/A"},
        "Color Counter": {"val": "N/A", "oid": "N/A"},
        "Black Toner Level": {"val": "N/A", "oid": "N/A"},
        "Cyan Toner Level": {"val": "N/A", "oid": "N/A"},
        "Magenta Toner Level": {"val": "N/A", "oid": "N/A"},
        "Yellow Toner Level": {"val": "N/A", "oid": "N/A"},
    }

    engine = SnmpEngine()
    auth = CommunityData(COMMUNITY_STRING, mpModel=1)
    target = await UdpTransportTarget.create((PRINTER_IP, 161), timeout=1.5, retries=1)
    context = ContextData()

    # --- 1. Direct Batch Request ---
    direct_oids = {
        "Model Information": "1.3.6.1.2.1.25.3.2.1.3.1",
        "Serial Number": "1.3.6.1.2.1.43.5.1.1.17.1",
        "Printer Status": "1.3.6.1.2.1.25.3.2.1.5.1",
        "Total Print Counter": "1.3.6.1.2.1.43.10.2.1.4.1.1",
        "Error State Bitmask": "1.3.6.1.2.1.25.3.5.1.2.1",
        "Console Line 1": "1.3.6.1.2.1.43.16.5.1.2.1.1",
        "Console Line 2": "1.3.6.1.2.1.43.16.5.1.2.1.2",
    }

    for idx in range(1, 7):
        direct_oids[f"Toner_Cur_{idx}"] = f"1.3.6.1.2.1.43.11.1.1.9.1.{idx}"
        direct_oids[f"Toner_Max_{idx}"] = f"1.3.6.1.2.1.43.11.1.1.8.1.{idx}"
        direct_oids[f"Toner_Desc_{idx}"] = f"1.3.6.1.2.1.43.11.1.1.6.1.{idx}"

    var_objects = [ObjectType(ObjectIdentity(oid)) for oid in direct_oids.values()]
    _, errorStatus, _, varBinds = await get_cmd(engine, auth, target, context, *var_objects)

    if varBinds:
        results = {key: varBinds[idx][1] for idx, key in enumerate(direct_oids.keys())}

        spec_data["Model Information"]["val"] = str(results["Model Information"])
        spec_data["Serial Number"]["val"] = str(results["Serial Number"])
        
        status_code = safe_int(results["Printer Status"])
        status_map = {1: "Unknown", 2: "Running (Normal)", 3: "Warning", 4: "Testing", 5: "Down / Error"}
        spec_data["Printer Status"]["val"] = status_map.get(status_code, f"Code {status_code}")
        spec_data["Total Print Counter"]["val"] = str(results["Total Print Counter"])

        # Hardware Alerts parsing
        err_val = results.get("Error State Bitmask")
        if err_val:
            raw_bytes = bytes(err_val)
            if raw_bytes:
                b0 = raw_bytes[0] if len(raw_bytes) > 0 else 0
                b1 = raw_bytes[1] if len(raw_bytes) > 1 else 0
                if b0 & 0x80: spec_data["Hardware Alerts"]["val"].append("Low Paper")
                if b0 & 0x40: spec_data["Hardware Alerts"]["val"].append("No Paper")
                if b0 & 0x20: spec_data["Hardware Alerts"]["val"].append("Low Toner")
                if b0 & 0x10: spec_data["Hardware Alerts"]["val"].append("No Toner")
                if b0 & 0x08: spec_data["Hardware Alerts"]["val"].append("Door Open")
                if b0 & 0x04: spec_data["Hardware Alerts"]["val"].append("Paper Jam")
                if b0 & 0x02: spec_data["Hardware Alerts"]["val"].append("Offline / Service Needed")
                if b1 & 0x80: spec_data["Hardware Alerts"]["val"].append("Output Tray Full")

        valid_alert_patterns = [
            r'No Paper', r'Paper Jam', r'Door Open', r'Cover Open',
            r'Toner', r'Gate Connection Error', r'Energy Saver',
            r'Service Call', r'Waste Toner', r'Load Paper'
        ]
        for line_key in ["Console Line 1", "Console Line 2"]:
            msg = str(results.get(line_key, "")).strip()
            if msg and any(re.search(p, msg, re.IGNORECASE) for p in valid_alert_patterns):
                clean_msg = re.sub(r'\{[0-9]+\}', '', msg).strip()
                if clean_msg and clean_msg not in spec_data["Hardware Alerts"]["val"]:
                    spec_data["Hardware Alerts"]["val"].append(clean_msg)

        if not spec_data["Hardware Alerts"]["val"]:
            spec_data["Hardware Alerts"]["val"] = ["None (Normal Operation)"]

        # Parse Toners + Attach direct OIDs
        toner_keys = {
            "black": "Black Toner Level",
            "cyan": "Cyan Toner Level",
            "magenta": "Magenta Toner Level",
            "yellow": "Yellow Toner Level"
        }
        for idx in range(1, 7):
            desc = str(results.get(f"Toner_Desc_{idx}", "")).lower()
            cur = safe_int(results.get(f"Toner_Cur_{idx}"))
            cap = safe_int(results.get(f"Toner_Max_{idx}"))

            for color_kw, spec_key in toner_keys.items():
                if color_kw in desc and "waste" not in desc:
                    # Record the dynamic level OID used for calculation
                    spec_data[spec_key]["oid"] = f"1.3.6.1.2.1.43.11.1.1.9.1.{idx}"
                    
                    if cur is not None and cap is not None and cap > 0 and cur >= 0:
                        spec_data[spec_key]["val"] = f"{round((cur / cap) * 100)}%"
                    elif cur in [-2, -3] or (cur is not None and cur < 0):
                        spec_data[spec_key]["val"] = "Low / Near Empty"

    # --- 2. Micro-Walk for Ricoh B&W and Color Counters ---
    async for (errorIndication, errorStatus, errorIndex, varBinds) in walk_cmd(
        engine, auth, target, context,
        ObjectType(ObjectIdentity("1.3.6.1.4.1.367.2.3.2.1.2.2.1.1")),
        lexicographicalMode=False
    ):
        if not errorIndication and not errorStatus:
            for varBind in varBinds:
                val = safe_int(varBind[1])
                oid_str = str(varBind[0])
                if val is not None and val > 0:
                    if oid_str.endswith(".1") and spec_data["Black & White Counter"]["val"] == "N/A":
                        spec_data["Black & White Counter"]["val"] = str(val)
                        spec_data["Black & White Counter"]["oid"] = oid_str
                    elif oid_str.endswith(".2") and spec_data["Color Counter"]["val"] == "N/A":
                        spec_data["Color Counter"]["val"] = str(val)
                        spec_data["Color Counter"]["oid"] = oid_str

    # --- OUTPUT DISPLAY WITH OIDs ---
    print(f"{'FIELD':<25} | {'VALUE':<28} | {'OID':<40}")
    print("-" * 98)
    for item, info in spec_data.items():
        val = info["val"]
        oid = info["oid"]
        if isinstance(val, list):
            val_str = ", ".join(val)
            print(f"{item:<25} | {val_str:<28} | {oid:<40}")
        else:
            print(f"{item:<25} | {str(val):<28} | {oid:<40}")
    print("==========================================================================================")

if __name__ == "__main__":
    asyncio.run(fetch_clean_spec_requirements())