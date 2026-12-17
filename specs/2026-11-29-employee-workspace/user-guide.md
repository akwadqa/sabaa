# Employee Workspace: User Guide

For the HR team at Saba. Employee Workspace is the page for employee data, official papers and paper renewals.

## Open the page

1. Open the **HR** workspace and click **Employee Workspace** at the top. You can also type "Employee Workspace" in the search bar.
2. The page opens on the list of active employees.

You need the HR User or HR Manager role.

The page follows your language. With Arabic as your language (your user settings), all labels, sections and messages show in Arabic, right to left.

## Find employees

- Use the **Papers** filters on the left to see employees with an expired paper, or a paper that expires in 30 or 60 days. Click a filter again to clear it.
- Use the **Department** filters to see one department.
- Type in **ID**, **Full Name** or **Designation** to search.
- Click **Nearest Expiry** to show the employee whose paper expires first at the top.
- Click **Open Report** to open the same employees in the Employee Master Info report. Use the report to export or print.

Click the menu button next to the page title to hide or show the filters. On a phone, tap it to open the filters.

## Add an employee

1. In the list, click **Add Employee**.
2. Enter the required fields: name, gender, date of birth, date of joining, status and company.
3. Click **Save**. The new employee opens in the page.
4. Fill in the rest of the data and record the papers in **Official Documents**.

## Change employee data

1. Click an employee.
2. Change the fields. "Not Saved" shows next to the name.
3. Click **Save**.

To change the photo, click the photo on the left and pick **Change**. Upload an image, as on the Employee form. **Remove** deletes the photo. The photo saves at once; other changes still need **Save**.

If someone else saved the same employee after you opened it, Save stops and the page loads the new data. Make your change again.

Vehicle fields (owner, fuel type, Istimara) save on the vehicle that is linked to the employee. A vehicle that still has the old fuel type "Petrol" shows an empty fuel type. Pick Normal or Premium before you save.

## Renew a paper

1. In **Official Documents**, click **Renew or edit** on the paper.
2. In **Document Renewal**, click **Renew**. For a paper with no copy, click **Add Copy**.
3. Enter the new number, dates and place of issue. Attach the scan.
4. Click **Submit for Approval**.
5. Click **Print Renewal Form**. The employee signs the form and puts a thumb print on it.

The form shows the From and Till dates of the new copy. If no renewal waits, it shows the current copy. It prints in English on the letter head chosen in Employee Workspace Settings (Sabaa).

The old copy stays valid until an HR Manager approves the new copy. You cannot start a second renewal of the same paper while one waits.

## Approve or reject a renewal

HR Managers see **Approve** and **Reject** in the **History** table.

- **Approve**: the new copy becomes the current copy. The new expiry date shows in the list, the report and the reminders.
- **Reject**: enter the reason. The current copy does not change.

## Correct a mistake

- To fix the current copy, change its fields in **Current Copy** and click **Update Current Copy**.
- To fix an old copy, click **Correct** in its History row, change the fields and click **Save Row**.

A correction does not need approval. The change shows in the document history. Correcting a renewal that waits for approval sends it back to the first approval level, and its approvers get a new notification.

## Expiry reminders

Users with the HR Manager role get an email and a notification 60 days and 30 days before:

- a current paper of an active employee expires
- a vehicle Istimara expires

## Give Work Accident Leave

Work Accident Leave is not in the leave policies. HR gives the days only to an employee who had an accident.

1. Open **Leave Allocation** and click **Add Leave Allocation**.
2. Select the employee and the leave type **Work Accident Leave**.
3. Enter the From Date and To Date of the leave period.
4. Enter the days in **New Leaves Allocated**, up to 180.
5. Click **Save**, then **Submit**.

The employee then applies for leave with the type Work Accident Leave. The system refuses more than 180 days in one period.

## Set the approvers and the reminder recipients

Open **Employee Workspace Settings** from the top of the **HR** workspace, or from the search bar. HR Managers and System Managers can change it.

**Approval Levels:** one row per level, in order. On each row, enter a Title (it prints under the signature box) and pick an Approver Role or an Approver User, not both.

- Example: 1. HR Manager (role HR Manager), 2. General Manager (user of the GM), 3. Chairman (user of the Chairman).
- A renewal waits at level 1 after Submit for Approval. Each approval moves it to the next level. After the last level, the new copy becomes current.
- When a renewal waits at a level, the approvers of that level get a notification.
- An approver must be able to open Employee Reference. Give the **Renewal Approver** role to approvers who have no HR role, for example the GM and the Chairman. The role lets them read, approve and reject renewals, not edit them. The settings do not save until they have it.

**Reminder Recipients:** the roles and users who get the 60 and 30 day expiry reminders for employee papers and Istimara.

**Renewal Form:** the letter head printed on the Document Renewal Form. It is Sabaa.

## Handover checklist (administrator)

Do these steps on the site before HR starts to use the page:

1. Give the role **HR Dashboard Access** to Hussien Said (`hussien@sabagroup.net`) and Ahmed Mostafa (`hr@sabagroup.net`). Only users with this role see the HR and HR Dashboard workspaces.
2. Give the role **Payroll Access** to Hussien Said and Mohammed Saad (`msaad@sabagroup.net`). Only users with this role can open payroll records (salary slips, salary structures, payroll entries, additional salary, gratuity) and payroll reports, and see the Payroll workspace. HR Manager and HR User no longer open payroll records. Employees still see their own salary slips.
3. Check that the HR users who must use the page have the HR User or HR Manager role.
4. Ask HR to set the fuel type of the 60 vehicles and to fill in the missing employee and vehicle data. Use the Employee Master Info report to find empty fields.
