import os
import openpyxl
from datetime import datetime, date

def mark_attendance(name, emp_id):
    # Update the master Excel file only
    return mark_attendance_excel(name)

def mark_attendance_excel(name):
    excel_file = "ATTENDANCE(PREVIOUS SEM).xlsx"
    if not os.path.exists(excel_file):
        print(f"[ERROR] Excel file {excel_file} not found.")
        return False
    
    try:
        wb = openpyxl.load_workbook(excel_file)
        sheet = wb.active
        today = date.today()
        today_str = today.strftime("%d-%m-%Y")
        
        # ─── 1. Find Date Column or TOTAL Column ─────────────────────────────
        date_col = -1
        total_col = -1
        last_data_col = 2
        
        for c in range(3, 500):
            val = sheet.cell(row=4, column=c).value
            val5 = sheet.cell(row=5, column=c).value
            if (val and isinstance(val, str) and "TOTAL" in val.upper()) or \
               (val5 and isinstance(val5, str) and "TOTAL" in val5.upper()):
                total_col = c
                break
                
            if val:
                val_date = None
                if isinstance(val, datetime): val_date = val.date()
                elif isinstance(val, date): val_date = val
                elif isinstance(val, str):
                    for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y"]:
                        try:
                            val_date = datetime.strptime(val.strip(), fmt).date()
                            break
                        except: continue
                
                if val_date == today:
                    date_col = c
                    break
                last_data_col = c
            else:
                if total_col == -1: last_data_col = c - 1
                break

        if date_col == -1:
            if total_col != -1:
                date_col = total_col
                sheet.insert_cols(total_col)
                total_col += 1
            else:
                date_col = last_data_col + 1
            sheet.cell(row=4, column=date_col).value = today_str

        # ─── 2. Find student row ──────────────────────────────────────────────
        student_row = -1
        for r in range(6, sheet.max_row + 1):
            s_name = sheet.cell(row=r, column=2).value
            if s_name and str(s_name).strip().upper() == name.strip().upper():
                student_row = r
                break
        
        if student_row != -1:
            sheet.cell(row=student_row, column=date_col).value = "P"
            
            # ─── 3. Update TOTAL Column ───────────────────────────────────────
            if total_col != -1:
                count = 0
                for c in range(3, total_col):
                    if sheet.cell(row=student_row, column=c).value == "P":
                        count += 1
                sheet.cell(row=student_row, column=total_col).value = count
                
            wb.save(excel_file)
            return True
        return False
    except Exception as e:
        print(f"Error updating Excel: {e}")
        return False

def add_student_to_excel(name):
    excel_file = "ATTENDANCE(PREVIOUS SEM).xlsx"
    if not os.path.exists(excel_file):
        return False
    
    try:
        wb = openpyxl.load_workbook(excel_file)
        sheet = wb.active
        
        # 1. Check if name already exists (Column 2, starting Row 6)
        for r in range(6, sheet.max_row + 1):
            s_name = sheet.cell(row=r, column=2).value
            if s_name and str(s_name).strip().upper() == name.strip().upper():
                return True # Already there
        
        # 2. Find first empty row in Column 2 (starting Row 6)
        new_row = -1
        last_sno = 0
        for r in range(6, 1000): # Scan up to 1000 rows
            sno_val = sheet.cell(row=r, column=1).value
            name_val = sheet.cell(row=r, column=2).value
            
            if sno_val and isinstance(sno_val, (int, float)):
                last_sno = int(sno_val)
                
            if (name_val is None or str(name_val).strip() == "") and \
               (sno_val is None or str(sno_val).strip() == ""):
                new_row = r
                break
        
        if new_row != -1:
            sheet.cell(row=new_row, column=1).value = last_sno + 1
            sheet.cell(row=new_row, column=2).value = name.strip().upper()
            wb.save(excel_file)
            return True
        return False
    except Exception as e:
        print(f"Error adding student to Excel: {e}")
        return False

def view_attendance_log():
    excel_file = "ATTENDANCE(PREVIOUS SEM).xlsx"
    if not os.path.exists(excel_file):
        print("No attendance log found.")
        return
    try:
        wb = openpyxl.load_workbook(excel_file, data_only=True)
        sheet = wb.active
        today = date.today()
        
        # Find today's column
        date_col = -1
        for c in range(3, 500):
            val = sheet.cell(row=4, column=c).value
            if val is None: break
            
            val_date = None
            if isinstance(val, datetime): val_date = val.date()
            elif isinstance(val, date): val_date = val
            elif isinstance(val, str):
                for fmt in ["%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y"]:
                    try:
                        val_date = datetime.strptime(val.strip(), fmt).date()
                        break
                    except: continue
            
            if val_date == today:
                date_col = c
                break
        
        if date_col == -1:
            print("No attendance marked for today yet.")
            return
            
        print(f"\n--- Attendance Log ({today.strftime('%d-%m-%Y')}) ---")
        for r in range(6, sheet.max_row + 1):
            if sheet.cell(row=r, column=date_col).value == "P":
                name = sheet.cell(row=r, column=2).value
                print(f"- {name}")
    except Exception as e:
        print(f"Error viewing log: {e}")
