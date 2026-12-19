import os
import json
import re
import sqlite3
import psycopg2
from psycopg2.extras import DictCursor
from functools import wraps
from pathlib import Path
from flask import Flask, flash, g, redirect, render_template, request, session, url_for, abort, jsonify
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv
from groq import Groq
from groq import GroqError
import time
from psycopg2 import IntegrityError as PostgresIntegrityError

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "formhelp.db"
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

class PostgresConnection:
    """Small compatibility wrapper so existing parameterised queries work on SQLite and PostgreSQL."""
    def __init__(self, url):
        self.conn = psycopg2.connect(url, cursor_factory=DictCursor, sslmode="require")
    def execute(self, sql, params=()):
        cur = self.conn.cursor()
        cur.execute(sql.replace("?", "%s"), params)
        return cur
    def executemany(self, sql, rows):
        cur = self.conn.cursor()
        cur.executemany(sql.replace("?", "%s"), rows)
        return cur
    def commit(self): self.conn.commit()
    def close(self): self.conn.close()
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "development-only-change-this-secret-key"), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

# Starter catalogue. Requirements are deliberately described as indicative; the official authority decides the final list.
SERVICE_SEEDS = [
("mahadbt-scholarships","MahaDBT scholarships","Education & Scholarships","Scholarships and fee-related benefits offered through Maharashtra's MahaDBT portal. The available schemes depend on the applicant's course, category, income and other conditions.","Students who meet the conditions of a specific scholarship or fee-reimbursement scheme. Eligibility differs by scheme and department.","Aadhaar details; current admission or bonafide proof; previous examination marksheet; income certificate where required; category certificate where applicable; bank account details; other scheme-specific proofs.","1. Open the official MahaDBT portal. 2. Register or sign in. 3. Complete the profile carefully. 4. Find the relevant department and scheme. 5. Read its current rules and upload the requested documents. 6. Submit and track the application.","https://mahadbt.maharashtra.gov.in/","Maharashtra"),
("national-scholarship-portal","National Scholarship Portal","Education & Scholarships","A central platform used for a range of scholarships from participating government departments and institutions.","Students meeting the eligibility conditions of a listed scholarship. Rules, income limits and academic requirements vary by scheme.","Commonly requested items may include student identity details, bank details, marksheets, admission proof, income or category certificates where applicable. Check the selected scheme's current list.","1. Visit the official portal. 2. Review the current scholarship notices and eligibility. 3. Complete the required student registration. 4. Fill in the application. 5. Upload the documents requested for that scheme. 6. Submit and monitor status.","https://scholarships.gov.in/","India"),
("income-certificate-maharashtra","Income Certificate","Certificates","A certificate issued by the competent authority to record a person's or family's income for an applicable purpose.","Applicants who need an income certificate and meet the local authority's requirements. The issuing authority may ask for additional proof based on the case.","Possible documents: identity proof, address proof, ration card where applicable, income evidence such as salary or employer proof, and self-declaration or affidavit if required.","1. Open the Maharashtra Aaple Sarkar portal. 2. Find the income certificate service. 3. Read the service-specific document list and timeline. 4. Apply online or follow the listed service-centre process. 5. Save the acknowledgement and track the request.","https://aaplesarkar.mahaonline.gov.in/","Maharashtra"),
("caste-certificate-maharashtra","Caste Certificate","Certificates","A certificate that records caste status for purposes where the relevant law or scheme requires it.","Applicants whose circumstances fall within the applicable state rules. Evidence and scrutiny requirements depend on the case and category.","Possible documents: identity and address proof, applicant or family records supporting caste claim, school or birth records where available, and other evidence requested by the competent authority.","1. Check the official Aaple Sarkar service page. 2. Read the current evidence requirements. 3. Prepare legible supporting records. 4. Submit through the prescribed channel. 5. Keep the acknowledgement for tracking.","https://aaplesarkar.mahaonline.gov.in/","Maharashtra"),
("domicile-certificate-maharashtra","Domicile Certificate","Certificates","Guidance for applying for a Maharashtra domicile or residence-related certificate through the state service system.","Applicants who satisfy the applicable residence and documentary conditions. The competent authority determines whether the evidence is sufficient.","Possible documents: identity proof, address proof, residence-related records, school or birth records where relevant, and declarations requested by the authority.","1. Visit Aaple Sarkar. 2. Search for the relevant domicile or residence certificate service. 3. Confirm the correct service and document list. 4. Submit the application. 5. Track it using the acknowledgement.","https://aaplesarkar.mahaonline.gov.in/","Maharashtra"),
("national-career-service","National Career Service","Employment & Skills","A government employment and career platform with jobseeker registration, career information and related services.","Jobseekers and other users who want to access the platform's services. Individual vacancies have their own eligibility criteria.","For a profile, keep contact details, education, skills and work experience (if any) ready. A particular vacancy may ask for additional documents.","1. Open the official NCS portal. 2. Register or sign in as appropriate. 3. Complete your profile accurately. 4. Search opportunities or career services. 5. Read each vacancy's requirements before applying.","https://www.ncs.gov.in/","India"),
("ayushman-bharat-pmjay","Ayushman Bharat PM-JAY","Health Schemes","Information about the Pradhan Mantri Jan Arogya Yojana and its beneficiary services. Coverage and access depend on scheme rules and beneficiary verification.","Eligible families identified under the applicable beneficiary database and current scheme rules. Do not assume eligibility from this summary alone.","Keep identity details and any available ration/family records ready for beneficiary search. The official system or helpdesk will confirm the documents needed for verification.","1. Visit the official PM-JAY website. 2. Use the beneficiary or eligibility option provided there. 3. Follow the official verification process. 4. Contact the scheme helpline or an authorised helpdesk if details do not match.","https://pmjay.gov.in/","India"),
("pm-kisan","PM-KISAN","Agriculture","A central income-support scheme for eligible landholding farmer families, subject to scheme rules and verification.","Farmer families meeting the scheme's current definition and exclusion rules. Land and beneficiary records are subject to verification by authorities.","Commonly relevant details include Aadhaar, bank account information and land-record details. The official portal may require additional information for a particular case.","1. Visit the official PM-KISAN portal. 2. Read current eligibility and exclusion rules. 3. Use the official registration or status service. 4. Enter details carefully. 5. Follow the portal's verification instructions.","https://pmkisan.gov.in/","India"),
("eshram-registration","e-Shram Registration","Social Welfare","The national database and services for eligible unorganised workers. Registration does not itself guarantee a particular benefit; scheme conditions still apply.","Workers who meet the current e-Shram registration conditions. Check the official portal for age, occupation and other requirements.","Keep Aadhaar-linked mobile access where required, bank account details and occupation information ready. Follow the portal's current instructions for cases without Aadhaar-linked mobile access.","1. Open the official e-Shram portal. 2. Read the current eligibility and registration guidance. 3. Complete self-registration or use an authorised assistance channel. 4. Review details before submission. 5. Save the registration information securely.","https://eshram.gov.in/","India"),
("aadhaar-update","Aadhaar Update & Services","Identity & Documents","Official UIDAI information and online services for Aadhaar downloads, selected updates, status checks and locating enrolment centres.","Aadhaar holders or residents seeking an Aadhaar-related service. Which tasks can be completed online depends on the service and UIDAI rules.","The accepted documents depend on the exact update. Check UIDAI's current accepted-document list before visiting or submitting a request.","1. Open UIDAI or the MyAadhaar portal. 2. Select the exact service. 3. Check whether it is online or requires a centre visit. 4. Review accepted documents and any fee. 5. Follow the official instructions and retain the acknowledgement.","https://uidai.gov.in/","India"),
("voter-services","Voter Services","Identity & Documents","Election Commission of India services for voter registration, corrections and other electoral-roll tasks.","Eligibility depends on electoral law and the specific service requested. Check the Election Commission's current instructions before applying.","The portal specifies the evidence needed for new enrolment, corrections or other requests. Keep relevant identity, age and residence evidence ready as applicable.","1. Open the ECI Voters' Service Portal. 2. Choose the correct service or form. 3. Read the instructions and required evidence. 4. Complete and submit the request. 5. Use the portal to track it.","https://voters.eci.gov.in/","India"),
("passport-seva","Passport Seva","Identity & Documents","The official Passport Seva portal for passport-related information, applications and appointment services.","Applicants must meet the applicable passport rules. Document requirements vary by applicant type and service.","Use the official document advisor for the exact case. Common categories include proof of address, proof of date of birth and identity-related records, but the final list depends on the application.","1. Open Passport Seva. 2. Read the applicant-specific instructions. 3. Register or sign in. 4. Complete the form and pay any applicable fee through the official portal. 5. Follow appointment and verification instructions.","https://www.passportindia.gov.in/","India"),
("senior-citizen-services","Senior Citizen Services Directory","Senior Citizens","A starting point for finding central and state government information about services and support for older adults. The responsible department and application process depend on the service and state.","Eligibility varies by service. Pension, healthcare, travel and welfare programmes may each have separate age, income, residence or other conditions.","Depending on the service, applicants may need age or date-of-birth proof, identity proof, residence proof, bank details or income-related evidence. Confirm the exact list with the responsible department.","1. Open the National Portal of India. 2. Search for the specific senior-citizen service or scheme. 3. Follow the link to the responsible ministry or state department. 4. Read its current eligibility and document instructions. 5. Apply only through the official channel.","https://www.india.gov.in/","India"),
]


# Priority Maharashtra and major central schemes added for the first public release.
# Details are intentionally cautious; applicants must verify current rules on the linked official portal.
SERVICE_SEEDS.extend([
("ladki-bahin-maharashtra","Mukhyamantri Majhi Ladki Bahin Yojana","Women & Social Welfare","Maharashtra's financial assistance scheme for eligible women. Benefit amount, eligibility and application windows are governed by current state rules.","Women who satisfy the current Maharashtra residence, age, family-income and other scheme conditions. Check current exclusions and amendments before applying.","Aadhaar details | Maharashtra residence proof where requested | bank account details (check Aadhaar linking requirement) | applicant photograph | income or ration-card evidence where required | self-declaration and scheme application details.","1. Open the official Maharashtra scheme portal. 2. Read the latest government resolution and eligibility conditions. 3. Register through the authorised channel. 4. Complete identity, residence and bank details. 5. Submit and retain the acknowledgement. 6. Track status through the official channel.","https://ladakibahin.maharashtra.gov.in/","Maharashtra"),
("sanjay-gandhi-niradhar","Sanjay Gandhi Niradhar Anudan Yojana","Social Welfare & Pensions","Maharashtra assistance programme for eligible vulnerable people and families under the state social assistance framework.","Applicants in the categories and income limits specified by the current state rules, including eligible destitute persons and other covered groups. Confirm category-specific conditions with the Tahsildar/official portal.","Identity proof | Maharashtra residence proof | age proof where applicable | income certificate | bank passbook details | photograph | disability or other category certificate only when applicable.","1. Contact the Tahsildar office or authorised state service centre. 2. Confirm the applicant category and current income conditions. 3. Obtain the current application form and document checklist. 4. Submit evidence. 5. Keep acknowledgement and follow up with the authority.","https://sjsa.maharashtra.gov.in/","Maharashtra"),
("shravanbal-pension","Shravanbal Seva Rajya Nivruttivetan Yojana","Senior Citizens & Pensions","Maharashtra social assistance pension for eligible older residents meeting the scheme's current criteria.","Older applicants who meet the age, income/BPL and residence conditions in the current government rules. Verify the current thresholds and whether another pension excludes eligibility.","Age proof | residence proof | income certificate or BPL evidence as applicable | bank passbook | photograph | identity proof | application declaration.","1. Check current eligibility with the Tahsildar or official state department. 2. Collect the current form and required proofs. 3. Submit through the prescribed office or service channel. 4. Obtain acknowledgement. 5. Track the application with the authority.","https://sjsa.maharashtra.gov.in/","Maharashtra"),
("ramai-awas","Ramai Awas Gharkul Yojana","Housing & Social Welfare","Maharashtra housing assistance programme for eligible Scheduled Caste and Neo-Buddhist households, subject to current selection and scheme rules.","Eligible SC/Neo-Buddhist households meeting current residence, housing, income and other conditions. Selection and priority depend on government guidelines and local verification.","Caste certificate | residence proof | identity proof | income certificate where required | land/house-site or ownership-related records as applicable | bank details | photograph | declaration.","1. Contact the Gram Panchayat/municipal body or district social welfare office. 2. Check current beneficiary selection and eligibility rules. 3. Obtain the current application/document list. 4. Submit through the notified local authority. 5. Follow up on verification and selection.","https://sjsa.maharashtra.gov.in/","Maharashtra"),
("shabari-gharkul","Shabari Adivasi Gharkul Yojana","Tribal Welfare & Housing","Maharashtra housing support for eligible Scheduled Tribe households under the Tribal Development Department.","Scheduled Tribe households satisfying the current housing, income, residence and beneficiary-selection conditions. Confirm district-wise implementation and exclusions.","ST caste certificate | identity and residence proof | land/house-site details where applicable | income evidence where required | bank details | photograph | declaration and local verification records.","1. Contact the Gram Panchayat or Integrated Tribal Development Project office. 2. Confirm current eligibility and beneficiary selection rules. 3. Collect the prescribed form and documents. 4. Submit for local verification. 5. Track through the responsible office.","https://tribal.maharashtra.gov.in/","Maharashtra"),
("dr-ambedkar-krushi-swavalamban","Dr. Babasaheb Ambedkar Krushi Swavalamban Yojana","Agriculture","Maharashtra agriculture support for eligible Scheduled Caste and Neo-Buddhist farmers for approved farm-development components.","SC/Neo-Buddhist farmers meeting current landholding, income, residence and component-specific criteria. The eligible components and limits can change; verify the live application notice.","Caste certificate | 7/12 and 8A land records | Aadhaar/identity proof | bank passbook | income certificate where required | water-source/electricity or technical evidence for the selected component | quotation/estimate if requested.","1. Visit the MahaDBT Farmer portal or agriculture office. 2. Select the current scheme and component. 3. Check land and category conditions. 4. Upload the documents requested for that component. 5. Follow selection, inspection and approval instructions.","https://mahadbt.maharashtra.gov.in/Farmer/","Maharashtra"),
("birsa-munda-krushi-kranti","Birsa Munda Krushi Kranti Yojana","Tribal Welfare & Agriculture","Maharashtra farm-development assistance for eligible Scheduled Tribe farmers under current Tribal Development Department rules.","ST farmers meeting current landholding, income, residence and selected-component requirements. Component-specific eligibility and geographic conditions must be confirmed.","ST caste certificate | 7/12 and 8A land records | identity proof | bank details | income certificate where required | technical/land/water evidence relevant to the selected farm component.","1. Check the current scheme notice with the Tribal Development/Agriculture office or MahaDBT Farmer portal. 2. Confirm component eligibility. 3. Prepare the official checklist. 4. Apply through the notified channel. 5. Complete verification as directed.","https://mahadbt.maharashtra.gov.in/Farmer/","Maharashtra"),
("bhausaheb-fundkar-orchard","Bhausaheb Fundkar Falbaag Lagvad Yojana","Agriculture & Horticulture","Maharashtra assistance for eligible farmers undertaking approved fruit-orchard plantation activities, subject to current crop and area rules.","Farmers meeting current land, crop, area, water and application conditions. Approved fruit crops, subsidy pattern and deadlines must be checked in the current notice.","7/12 and 8A land records | Aadhaar/identity proof | bank details | water-source details where requested | site/plantation information | quotation or nursery/planting evidence when specified.","1. Contact the Agriculture/Horticulture office or check the state agriculture portal. 2. Confirm eligible crops and land conditions. 3. Apply in the notified period. 4. Complete site verification and follow approved planting instructions. 5. Submit bills or completion evidence if required.","https://krishi.maharashtra.gov.in/","Maharashtra"),
("pm-fasal-bima","Pradhan Mantri Fasal Bima Yojana","Agriculture & Crop Insurance","Crop insurance programme for notified crops and areas, with enrolment and claim conditions governed by current season notifications.","Farmers cultivating notified crops in notified areas and meeting the current season's enrolment conditions. Cut-off dates and rules differ by season and state notification.","Aadhaar/identity details | bank account | land records or valid cultivation/tenancy evidence accepted for the season | sowing/crop details | mobile contact details. Exact proofs depend on farmer category and season.","1. Check the current season's Maharashtra crop and area notification. 2. Apply through the official portal, insurer or authorised channel before the deadline. 3. Provide crop and land/cultivation details. 4. Save the receipt/policy number. 5. Follow official claim reporting instructions if a loss occurs.","https://pmfby.gov.in/","India"),
("pmay-urban-2","Pradhan Mantri Awas Yojana – Urban 2.0","Housing","Central housing programme for eligible urban families under the current PMAY-U 2.0 verticals and guidelines.","Urban households meeting the current income, housing-ownership and vertical-specific criteria. Eligibility and benefits differ by vertical and city implementation.","Aadhaar/identity proof | family details | income evidence | current address proof | bank details | land/house documents where relevant to the selected vertical | declarations required by the portal.","1. Check PMAY-U 2.0 official guidelines and the available vertical. 2. Contact the Urban Local Body or authorised channel. 3. Confirm household eligibility. 4. Submit the application and evidence. 5. Track verification with the local authority.","https://pmay-urban.gov.in/","India"),
("lek-ladki","Lek Ladki Yojana","Women & Child Development","Maharashtra support scheme for eligible girl children from qualifying families, with benefits linked to prescribed milestones and conditions.","Girl children and families meeting current birth-date, residence, ration-card, income and other state conditions. Confirm the latest government resolution and eligibility before applying.","Birth certificate | Maharashtra residence evidence | yellow/orange ration card as applicable under current rules | income certificate where required | parents' identity proof | bank/post-office account details as specified | school or milestone evidence when claiming later instalments.","1. Contact the Anganwadi/Child Development Project Officer or authorised local office. 2. Confirm the current eligibility and instalment conditions. 3. Obtain the prescribed application. 4. Submit birth, family and other proofs. 5. Keep records for later milestone claims.","https://womenchild.maharashtra.gov.in/","Maharashtra"),
("cmegp-maharashtra","Chief Minister Employment Generation Programme (CMEGP)","Business & Self-Employment","Maharashtra's credit-linked subsidy programme supporting eligible new micro-enterprises, subject to current project and applicant conditions.","Eligible applicants proposing a new enterprise and meeting current age, education, project-cost, residence and other guidelines. Existing-unit and activity exclusions apply; verify the current rules.","Aadhaar/PAN | Maharashtra domicile/residence proof | photograph | education proof where required | project report | quotations | category certificate where claiming special category benefit | bank details and other lender-requested documents.","1. Read the current CMEGP guidelines. 2. Prepare a viable project report and cost estimates. 3. Apply through the official state portal. 4. Complete scrutiny and bank appraisal. 5. Attend training or verification if directed. 6. Follow sanction and disbursement instructions.","https://maha-cmegp.gov.in/","Maharashtra"),
])

# Official-source-backed document guidance. Each entry is intentionally scoped to the exact
# service or form described by its source; it is not a universal list for every scheme.
OFFICIAL_DOCUMENT_UPDATES = {
    "mahadbt-scholarships": (
        "Aadhaar details / Aadhaar authentication | current admission or bonafide certificate | latest examination marksheet | income certificate (for schemes that require it) | caste/category certificate and caste validity certificate (where applicable) | domicile certificate (where applicable) | bank account details and passbook information | CAP allotment letter (for applicable professional-course schemes) | hostel certificate (for hostellers where required). The exact list changes by department and individual MahaDBT scheme.",
        "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51AE0CB048159E784170A4F3BD768B3A64E4772B0EF7B9990B2"
    ),
    "national-scholarship-portal": (
        "Aadhaar number (or the alternative permitted in the current NSP instructions) | student identity and contact details | bank passbook/account details | current admission or bonafide certificate | marksheets | income certificate, caste/community certificate and domicile proof only where the selected scholarship asks for them | institution/course details. The exact list is scheme-specific. Keep scans in the file format and size specified by the live application.",
        "https://scholarships.gov.in/public/FAQ/NSP_SOP.pdf"
    ),
    "income-certificate-maharashtra": (
        "Official Aaple Sarkar checklist: one proof of identity (examples listed include PAN, passport, RSBY card, Aadhaar, voter ID, driving licence, MNREGA job card, applicant photo or government/semi-government ID) | one proof of address (examples include passport, water bill, ration card, Aadhaar, voter ID, telephone/electricity bill, driving licence, property-tax receipt, 7/12 & 8A extract or rent receipt) | age proof for a minor where applicable (examples include birth certificate, bonafide certificate, school-leaving certificate or primary-school entry) | self-declaration and any other document specified by the service checklist. Additional income evidence may be requested based on the applicant's case and portal form. Confirm the live checklist before submission.",
        "https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Income%20Certificate.pdf"
    ),
    "pm-kisan": (
        "Keep the farmer's Aadhaar number (or the alternative identity permitted by current instructions), bank account number and IFSC, and landholding/revenue-record details ready. The official operational guidelines list farmer identity, bank and location/land attributes for beneficiary records. State verification and current portal instructions determine which land records or supporting papers must actually be uploaded | do not treat this as a universal upload list.",
        "https://pmkisan.gov.in/Documents/RevisedPM-KISANOperationalGuidelines%28English%29.pdf"
    ),
    "eshram-registration": (
        "Official e-Shram registration information: Aadhaar number, mobile number linked with Aadhaar, and savings bank account number with IFSC. If the mobile is not linked with Aadhaar, the official FAQ says the worker can use a CSC/SSK assisted biometric registration route. The FAQ says workers need to carry Aadhaar number and mobile for CSC registration | do not add income or education certificates as universal requirements.",
        "https://eshram.gov.in/faqs"
    ),
    "voter-services": (
        "For new voter enrolment using Form 6: one accepted age/date-of-birth proof (the form lists birth certificate, Aadhaar, PAN, driving licence, Class X/XII certificate showing DOB, passport, or another document if none is available) | one accepted residence proof (the form lists water/electricity/gas bill, Aadhaar, current bank/post-office passbook, passport, land record, registered rent deed or sale deed, or another specified proof) | recent passport-size colour photograph | completed declaration. Aadhaar is requested for authentication, but Form 6 includes an option to state that the applicant cannot furnish it. These requirements are for Form 6 new enrolment, not every voter service.",
        "https://voters.eci.gov.in/formspdf/Form_6_English.pdf"
    ),
    "passport-seva": (
        "Passport documents depend on fresh/re-issue, age, address, date of birth, and special circumstances. Use the Passport Seva Document Advisor for the applicant's exact case. Carry original documents plus one set of self-attested photocopies as instructed by Passport Seva. Do not rely on a generic fixed list | the jurisdictional Passport Office may specify additional documents.",
        "https://services1.passportindia.gov.in/psp/docAdvisor/attachmentAdvFreshInp"
    ),
    "aadhaar-update": (
        "Documents depend on the exact Aadhaar task. UIDAI separates Proof of Identity (POI), Proof of Address (POA), Date of Birth (DOB) and Proof of Relationship (POR). For enrolment/name update, provide an accepted POI | for address update, an accepted POA in the applicant's name or an allowed UIDAI address-validation route | for DOB update, an accepted DOB document | for HoF/child enrolment, an accepted POR document. Check UIDAI's current List of Acceptable Documents for the exact transaction.",
        "https://uidai.gov.in/en/my-aadhaar"
    ),
    "ayushman-bharat-pmjay": (
        "For beneficiary identification, the National Health Authority privacy policy describes identity and relationship information and examples of accepted identity/address evidence such as Aadhaar, ration card, MNREGA job card, driving licence, voter ID, birth certificate, passport, PAN or another government photo ID, plus a proof-of-relationship document where applicable. This is an illustrative set from the policy, not a promise that every item is accepted in every state. Use the official beneficiary system/state helpdesk to confirm the case-specific documents.",
        "https://beneficiary.nha.gov.in/nha/NHA-data-privacy-policy.html"
    ),
}

# Structured document guidance researched from official government sources.
# status: required = listed as a requirement; conditional = only for stated cases;
# choose_one = one item from this alternatives group; prepare = information to keep ready.
DOCUMENT_GUIDES = {
    "mahadbt-scholarships": {
        "intro": "MahaDBT is a portal hosting many different scholarships. There is no single document list for every scholarship. Select the exact scheme below; do not upload every item shown across different schemes.",
        "tracks": {
            "postmatric-sc": {"label": "Government of India Post-Matric Scholarship (SC / Neo-Buddhist)", "source": "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A20E2AADEC5FCAFCAA9EF15C9E7BE6DA49EFF8397D1CB5063", "items": [
                ("Income Certificate issued by Tahsildar", "Income evidence for the family; official scheme page lists this certificate.", "Income & finance", "required"),
                ("Caste Certificate", "Issued by the competent Maharashtra authority to establish SC / Neo-Buddhist category.", "Category", "required"),
                ("Caste Validity Certificate", "Required by the listed scheme; check the applicable course and current portal rule.", "Category", "required"),
                ("Marksheet of the last appeared examination", "Academic result for the latest completed examination.", "Education", "required"),
                ("SSC or HSC marksheet", "The scheme page lists SSC/HSC marksheet as applicable.", "Education", "conditional"),
                ("Father's death certificate", "Only if the scheme/application asks for it because the father is deceased.", "Family", "conditional"),
                ("Hostel certificate", "Only when claiming a hosteller-related benefit.", "Residence", "conditional"),
                ("CAP allotment letter", "Only for professional courses admitted through CAP, where applicable.", "Admission", "conditional")
            ]},
            "shahu-ebc-tech": {"label": "Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulk Shishyavrutti (Technical Education)", "source": "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A7F4D327BDEB7125DE0BA4AE1C51180C272281017EBEF6F7C", "items": [
                ("SSC (10th) marksheet and marksheets of subsequent examinations", "Academic records from 10th onward, as listed for fresh applications.", "Education", "required"),
                ("Maharashtra Domicile Certificate", "Proof of Maharashtra domicile.", "Residence", "required"),
                ("Previous-year family annual Income Certificate", "Income certificate for the previous financial year.", "Income & finance", "required"),
                ("Undertaking: no more than two beneficiaries from the family in the current year", "Family declaration in the format required by the scheme.", "Declaration", "required"),
                ("CAP admission-related document", "Proof of admission through the Centralized Admission Process.", "Admission", "required"),
                ("Previous-year marksheet", "For renewal applications.", "Education", "conditional")
            ]},
            "vocational-st": {"label": "Vocational Education Maintenance Allowance (Tribal Development Department)", "source": "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51A150D8D3BD5BBF9E579F0BA8D2D926043D82C17776CB73469", "items": [
                ("Scheduled Tribe (ST) Caste Certificate", "Proof of ST category.", "Category", "required"),
                ("Family Income Certificate", "Proof of family income for the scheme's income conditions.", "Income & finance", "required"),
                ("Previous year's marksheet", "Academic progression record.", "Education", "required"),
                ("Caste Validity Certificate", "Listed in the scheme document list; confirm current applicability for the applicant.", "Category", "required"),
                ("Declaration of Rector / Hostel Superintendent", "Required for the hostel-related allowance as listed by the scheme.", "Hostel", "conditional")
            ]},
            "shahu-merit-sc": {"label": "Rajarshri Chhatrapati Shahu Maharaj Merit Scholarship (SC)", "source": "https://mahadbt.maharashtra.gov.in/SchemeData/SchemeData?str=E9DDFA703C38E51ADF0B5B3136AAAD4C06BEFD7079D45EBAADC7F5BA9DCAA1F3", "items": [
                ("Caste Certificate", "Proof that the student belongs to the SC category.", "Category", "required"),
                ("10th standard marksheet", "Proof of SSC marks for the scheme's merit condition.", "Education", "required"),
                ("Transfer Certificate / Leaving Certificate", "School transfer or leaving record.", "Education", "required"),
                ("11th standard admission receipt", "Proof of admission to Class 11.", "Admission", "required")
            ]}
        }
    },
    "national-scholarship-portal": {"intro": "NSP is a platform, not one scholarship. OTR registration has its own requirements; the supporting documents for the scholarship application are decided by the specific scheme. This page separates the OTR essentials from scheme-dependent documents.", "items": [
        ("Active mobile number", "Needed for One Time Registration (OTR) and reference number communication.", "Contact", "required"),
        ("Aadhaar number / identity details as specified in current OTR instructions", "Aadhaar is stated as required for OTR; use the current NSP instructions for exceptions or alternate routes.", "Identity", "required"),
        ("NSP OTR App and Aadhaar Face RD service on an Android device", "The current OTR instructions describe app-based face authentication to generate OTR.", "Digital process", "required"),
        ("Bank account number and IFSC", "Keep correct, active bank details ready for scholarship payment; scheme rules may require Aadhaar seeding.", "Income & finance", "prepare"),
        ("Admission / bonafide certificate", "Upload only if required by the selected scholarship's current document list.", "Education", "conditional"),
        ("Previous examination marksheets", "Academic evidence requested by many individual scholarships; exact years depend on the scheme.", "Education", "conditional"),
        ("Income certificate", "Only if the selected scholarship asks for family-income evidence.", "Income & finance", "conditional"),
        ("Caste / community certificate", "Only for scholarships with category-based eligibility.", "Category", "conditional"),
        ("Domicile / residence certificate", "Only if required by the selected scheme.", "Residence", "conditional")
    ], "source": "https://scholarships.gov.in/otrapplication/"},
    "income-certificate-maharashtra": {"intro": "Maharashtra Aaple Sarkar's published checklist groups documents by proof category. Usually one accepted item from each applicable group is selected; do not treat every alternative as mandatory.", "groups": [
        {"label":"Proof of identity — choose any ONE", "mode":"choose_one", "items":[
            ("PAN Card", "One accepted identity proof from this group.", "Identity", "choose_one"),("Passport", "One accepted identity proof from this group.", "Identity", "choose_one"),("RSBY Card", "One accepted identity proof from this group.", "Identity", "choose_one"),("Aadhaar Card", "One accepted identity proof from this group.", "Identity", "choose_one"),("Voter ID Card", "One accepted identity proof from this group.", "Identity", "choose_one"),("Driving Licence", "One accepted identity proof from this group.", "Identity", "choose_one"),("MNREGA Job Card", "One accepted identity proof from this group.", "Identity", "choose_one"),("Applicant photograph", "Listed as an identity option in the published checklist.", "Identity", "choose_one"),("Government / semi-government organisation identity card", "One accepted identity proof from this group.", "Identity", "choose_one") ]},
        {"label":"Proof of address — choose any ONE", "mode":"choose_one", "items":[
            ("Passport", "One accepted address proof from this group.", "Address", "choose_one"),("Water bill", "One accepted address proof from this group.", "Address", "choose_one"),("Ration Card", "One accepted address proof from this group.", "Address", "choose_one"),("Aadhaar Card", "One accepted address proof from this group.", "Address", "choose_one"),("Voter ID Card", "One accepted address proof from this group.", "Address", "choose_one"),("Telephone bill", "One accepted address proof from this group.", "Address", "choose_one"),("Driving Licence", "One accepted address proof from this group.", "Address", "choose_one"),("Electricity bill", "One accepted address proof from this group.", "Address", "choose_one"),("Property tax receipt", "One accepted address proof from this group.", "Address", "choose_one"),("7/12 and 8A extracts / rent receipt", "One accepted address proof from this group.", "Address", "choose_one") ]},
        {"label":"Other / case-specific documents", "mode":"individual", "items":[
            ("Medical / health officer certificate", "Only when applying for the medical-facility purpose mentioned in the checklist.", "Other", "conditional"),("Minor's age proof (for example birth / school record)", "Only when the applicant is a minor and the service asks for age proof.", "Other", "conditional") ]}
    ], "source": "https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Income%20Certificate.pdf"},
    "caste-certificate-maharashtra": {"intro": "The Maharashtra published checklist requires proof from each category. Select one identity proof, one address proof and one relevant caste / residence evidence item. The authority may seek additional lineage records depending on the case.", "groups": [
        {"label":"Proof of identity — choose any ONE", "mode":"choose_one", "items":[("PAN Card","One accepted identity proof.","Identity","choose_one"),("Passport","One accepted identity proof.","Identity","choose_one"),("RSBY Card","One accepted identity proof.","Identity","choose_one"),("MNREGA Job Card","One accepted identity proof.","Identity","choose_one"),("Driving Licence","One accepted identity proof.","Identity","choose_one"),("Applicant photograph","Listed as an identity option.","Identity","choose_one"),("Government / semi-government identity card","One accepted identity proof.","Identity","choose_one")]},
        {"label":"Proof of address — choose any ONE", "mode":"choose_one", "items":[("Passport","One accepted address proof.","Address","choose_one"),("Water bill","One accepted address proof.","Address","choose_one"),("Ration Card","One accepted address proof.","Address","choose_one"),("Aadhaar Card","One accepted address proof.","Address","choose_one"),("Voter ID Card","One accepted address proof.","Address","choose_one"),("Telephone bill","One accepted address proof.","Address","choose_one"),("Driving Licence","One accepted address proof.","Address","choose_one"),("Electricity bill","One accepted address proof.","Address","choose_one"),("Property tax receipt","One accepted address proof.","Address","choose_one"),("7/12 and 8A extracts / rent receipt","One accepted address proof.","Address","choose_one")]},
        {"label":"Other supporting document — choose any ONE option listed by Aaple Sarkar", "mode":"choose_one", "items":[("Documentary evidence of caste and ordinary residence before the caste notification date","Historical evidence supporting the caste claim; exact acceptable record depends on the case.","Category","choose_one"),("Affidavit","One of the other-document options listed in the published checklist; use the prescribed format if requested.","Declaration","choose_one"),("8A extract","One of the other-document options listed in the published checklist.","Category","choose_one")]}
    ], "source": "https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Caste%20Certificate.pdf"},
    "domicile-certificate-maharashtra": {"intro": "The Maharashtra service is titled Age, Nationality and Domicile Certificate. Select one identity proof and one address proof, then prepare the applicable residence / age evidence. The published checklist contains additional case-dependent items.", "groups": [
        {"label":"Proof of identity — choose any ONE", "mode":"choose_one", "items":[("PAN Card","One accepted identity proof.","Identity","choose_one"),("Passport","One accepted identity proof.","Identity","choose_one"),("RSBY Card","One accepted identity proof.","Identity","choose_one"),("Aadhaar Card","One accepted identity proof.","Identity","choose_one"),("Voter ID Card","One accepted identity proof.","Identity","choose_one"),("Driving Licence","One accepted identity proof.","Identity","choose_one"),("MNREGA Job Card","One accepted identity proof.","Identity","choose_one"),("Applicant photograph / signature","Listed as identity options in the service checklist.","Identity","choose_one"),("Government / semi-government identity card","One accepted identity proof.","Identity","choose_one")]},
        {"label":"Proof of address — choose any ONE", "mode":"choose_one", "items":[("Passport","One accepted address proof.","Address","choose_one"),("Water bill","One accepted address proof.","Address","choose_one"),("Ration Card","One accepted address proof.","Address","choose_one"),("Aadhaar Card","One accepted address proof.","Address","choose_one"),("Voter ID Card","One accepted address proof.","Address","choose_one")]},
        {"label":"Other residence evidence — choose any ONE where this category applies", "mode":"choose_one", "items":[("Water bill","One of the additional residence evidence options listed.","Address","choose_one"),("Ration Card","One of the additional residence evidence options listed.","Address & family","choose_one"),("Rent receipt","One of the additional residence evidence options listed.","Address","choose_one"),("Voter list entry","One of the additional residence evidence options listed.","Address","choose_one"),("Telephone bill","One of the additional residence evidence options listed.","Address","choose_one"),("Electricity bill","One of the additional residence evidence options listed.","Address","choose_one"),("Property tax receipt / property registration fee","One of the additional residence evidence options listed.","Address","choose_one"),("7/12 and 8A extract","One of the additional residence evidence options listed.","Address","choose_one"),("Residence proof from Talathi","One of the local residence proof options listed.","Address","choose_one"),("Residence proof from Gram Sevak","One of the local residence proof options listed.","Address","choose_one"),("Residence proof from Bill Collector","One of the local residence proof options listed.","Address","choose_one")]},
        {"label":"Minor applicant — age proof, choose any ONE", "mode":"choose_one", "items":[("SFC Certificate","One of the minor age proof options listed.","Age","choose_one"),("Bonafide Certificate","One of the minor age proof options listed.","Age","choose_one"),("School Leaving Certificate","One of the minor age proof options listed.","Age","choose_one"),("Father's Domicile Certificate","One of the minor age proof options listed.","Age","choose_one"),("Primary school entry extract","One of the minor age proof options listed.","Age","choose_one")]},
        {"label":"Additional mandatory declaration / supporting record", "mode":"individual", "items":[("Self-declaration","Listed as mandatory in the additional-document section.","Declaration","required"),("Other document apart from the above list","The published checklist labels this as mandatory; authority may specify what is suitable for the applicant's case.","Other","required")]}
    ], "source": "https://aaplesarkar.mahaonline.gov.in/pdf/Fees%2C%20Procedure%2C%20Checklist_Domicile%20Certificate.pdf"},
    "national-career-service": {"intro": "NCS registration asks for a unique identity number and profile information. The NCS handbook describes these identity options and supporting documents for a detailed profile; a specific job vacancy can ask for more.", "groups": [
        {"label":"Registration — provide ONE unique identity number", "mode":"choose_one", "items":[("PAN Card number","One of the identity numbers listed in the NCS jobseeker handbook.","Identity","choose_one"),("Voter ID number","One of the identity numbers listed in the NCS jobseeker handbook.","Identity","choose_one"),("Passport number","One of the identity numbers listed in the NCS jobseeker handbook.","Identity","choose_one"),("Driving Licence number","One of the identity numbers listed in the NCS jobseeker handbook.","Identity","choose_one"),("UAN number","One of the identity numbers listed in the NCS jobseeker handbook.","Identity","choose_one")]},
        {"label":"Profile documents — upload relevant items for your profile", "mode":"individual", "items":[("Resume / CV","Useful for job applications and profile completion.","Employment","prepare"),("Education passing certificates","Upload relevant qualifications under education profile.","Education","conditional"),("Final marksheets","Upload marksheets relevant to qualifications entered.","Education","conditional"),("Caste certificate","Only if applicable and relevant to a vacancy / profile field.","Category","conditional"),("Disability certificate","Only if applicable and relevant to profile / vacancy.","Other","conditional"),("Work experience details / proof","Only if you have prior work experience and a vacancy asks for proof.","Employment","conditional") ]}
    ], "source": "https://www.ncs.gov.in/User_Manuals/Jobseeker%20Handbook.pdf"},
    "ayushman-bharat-pmjay": {"intro": "PM-JAY beneficiary identification is based on the beneficiary database and state process. The NHA privacy policy lists examples of identity, address and relationship data collected; these examples are not a universal requirement to submit every document. Keep the documents relevant to the state verification flow ready.", "groups": [
        {"label":"Identity / address evidence — use the accepted proof requested by the state system", "mode":"choose_one", "items":[("Aadhaar Card","One possible identity / address evidence item listed by NHA.","Identity","choose_one"),("Ration Card","One possible family / address evidence item.","Address & family","choose_one"),("MNREGA Job Card","One possible identity / address evidence item.","Identity","choose_one"),("Driving Licence","One possible identity evidence item.","Identity","choose_one"),("Voter ID (EPIC)","One possible identity / address evidence item.","Identity","choose_one"),("Birth Certificate","One possible identity / age evidence item.","Age","choose_one"),("Passport","One possible identity / address evidence item.","Identity","choose_one"),("PAN Card","One possible identity evidence item.","Identity","choose_one"),("Other valid government photo ID accepted by the state","Use only if accepted by the state verification system.","Identity","choose_one")]},
        {"label":"Family relationship evidence", "mode":"individual", "items":[("Proof of Relationship (PoR)","May be needed to establish relationship with the listed beneficiary / family record.","Address & family","conditional"),("Beneficiary name / relative details and date of birth","Keep the details consistent with the beneficiary record.","Personal details","prepare")]}
    ], "source": "https://beneficiary.nha.gov.in/nha/NHA-data-privacy-policy.html"},
    "pm-kisan": {"intro": "The PM-KISAN portal's required beneficiary attributes include identity and bank details; the state identifies and verifies landholding farmer families using land records. This is not a universal upload list. Keep the following information / records ready for state verification.", "items": [
        ("Aadhaar number (or permitted alternate identity where applicable)", "Identity attribute in the official beneficiary record; current portal eKYC is mandatory for registered farmers.", "Identity", "required"),
        ("Bank account number", "Required beneficiary bank attribute for DBT.", "Income & finance", "required"),
        ("Bank IFSC code", "Required bank-branch identifier for payment routing.", "Income & finance", "required"),
        ("Land ownership / revenue record details", "State verifies landholding using existing land records; keep relevant survey / khasra / 7/12 or equivalent record details ready.", "Occupation & land", "required"),
        ("Farmer family / self-declaration details", "State verification includes the scheme declaration and exclusion checks.", "Declaration", "conditional"),
        ("Mobile number", "Useful for communication and portal access; check current portal requirement for the specific action.", "Contact", "prepare")
    ], "source": "https://pmkisan.gov.in/Documents/RevisedPM-KISANOperationalGuidelines%28English%29.pdf"},
    "eshram-registration": {"intro": "The Ministry of Labour FAQ states two essential items for registration. A worker without an Aadhaar-linked mobile can register through biometric authentication at a CSC / SSK. Income and education certificates are not required for e-Shram registration according to the FAQ.", "items": [
        ("Aadhaar number", "Essential registration detail listed in the Ministry FAQ.", "Identity", "required"),
        ("Mobile number linked with Aadhaar", "Essential for self-registration and OTP authentication.", "Contact", "required"),
        ("CSC / SSK biometric registration route", "If Aadhaar-linked mobile is unavailable, visit a CSC / SSK and carry Aadhaar number and mobile for assisted biometric registration.", "Registration route", "conditional"),
        ("Savings bank account details", "Keep account details ready for profile / benefit-related services; FAQ's essential registration answer names Aadhaar and linked mobile.", "Income & finance", "prepare")
    ], "source": "https://eshram.gov.in/faqs"},
    "aadhaar-update": {"intro": "Aadhaar documents depend on the exact transaction. UIDAI separates Proof of Identity (POI), Proof of Address (POA), Date of Birth (DOB) and Proof of Relationship (POR). Select the update task and use an accepted document from UIDAI's current list.", "groups": [
        {"label":"Select the proof category needed for your update", "mode":"individual", "items":[("Proof of Identity (POI)","Required for enrolment / identity or name-related transactions; accepted document must match UIDAI's current list.","Identity","conditional"),("Proof of Address (POA)","Required for an address update; document must meet UIDAI's current accepted-document rules.","Address","conditional"),("Date of Birth proof (DOB)","Required for a date-of-birth update.","Age","conditional"),("Proof of Relationship (POR)","Required for Head-of-Family based enrolment or child enrolment where applicable.","Address & family","conditional") ]},
        {"label":"Examples of UIDAI-accepted document types (choose only the type relevant to your request)", "mode":"individual", "items":[("Passport","UIDAI lists passport as a common document that can serve as POI and POA.","Identity","conditional"),("Ration Card","UIDAI lists ration card among common POI / POA documents.","Address & family","conditional"),("Voter ID Card","UIDAI lists voter identity card among common POI / POA documents.","Identity","conditional"),("Domicile / Resident Certificate","UIDAI lists these among common POI / POA examples.","Address","conditional"),("School leaving / transfer certificate with photograph","Listed as an example of POI only.","Education","conditional"),("Electricity / water / gas / telephone bill (within UIDAI validity window)","Listed as an example of POA only; check current age limit and accepted format.","Address","conditional"),("Birth certificate / other accepted DOB document","Use an item in UIDAI's current DOB list for a DOB update.","Age","conditional") ]}
    ], "source": "https://uidai.gov.in/en/aadhaar-online-services"},
    "voter-services": {"intro": "The list below is specifically for NEW VOTER ENROLMENT using Form 6. Correction, shifting, replacement EPIC and other forms have different requirements.", "groups": [
        {"label":"Age / date-of-birth proof — choose any ONE", "mode":"choose_one", "items":[("Birth certificate issued by competent local body / Registrar","One accepted age proof listed in Form 6.","Age","choose_one"),("Aadhaar Card","One accepted age proof listed in Form 6.","Age","choose_one"),("PAN Card","One accepted age proof listed in Form 6.","Age","choose_one"),("Driving Licence","One accepted age proof listed in Form 6.","Age","choose_one"),("Class X / XII certificate showing date of birth","One accepted age proof listed in Form 6.","Education","choose_one"),("Indian Passport","One accepted age proof listed in Form 6.","Identity","choose_one"),("Other specified document if none of the listed proofs is available","Use the form's other-document field and follow ERO instructions.","Other","choose_one")]},
        {"label":"Residence proof — choose any ONE", "mode":"choose_one", "items":[("Water / electricity / gas connection bill (at least one year)","One accepted residence proof listed in Form 6.","Address","choose_one"),("Aadhaar Card","One accepted residence proof listed in Form 6.","Address","choose_one"),("Current passbook of nationalised / scheduled bank or post office","One accepted residence proof listed in Form 6.","Income & finance","choose_one"),("Indian Passport","One accepted residence proof listed in Form 6.","Identity","choose_one"),("Revenue land-owning record / KisanBahi","One accepted residence proof listed in Form 6.","Occupation & land","choose_one"),("Registered rent lease deed (tenant)","One accepted residence proof listed in Form 6.","Address","choose_one"),("Registered sale deed (own house)","One accepted residence proof listed in Form 6.","Address","choose_one")]},
        {"label":"Other application items", "mode":"individual", "items":[("Recent passport-size colour photograph","Attach the photograph as instructed in Form 6.","Photo & signature","required"),("Completed Form 6 declaration","Complete the applicant declaration in the form.","Declaration","required"),("Aadhaar number or declaration that applicant cannot furnish Aadhaar","Form 6 includes both the Aadhaar field and an option for inability to furnish it.","Identity","required")]}
    ], "source": "https://voters.eci.gov.in/formspdf/Form_6_English.pdf"},
    "passport-seva": {"intro": "Passport documents are applicant-specific. This guide covers the standard fresh-passport document categories; the exact accepted proofs depend on age, fresh / re-issue, address, date of birth and special circumstances. Bring originals plus one set of self-attested photocopies as instructed.", "groups": [
        {"label":"Document categories to prepare — exact proof is selected by applicant circumstances", "mode":"individual", "items":[("Proof of present address","Select an accepted address proof from Passport Seva's current Document Advisor.","Address","required"),("Proof of date of birth","Required according to the applicant's age / birth date rules and document advisor.","Age","required"),("Proof of non-ECR category (if claiming non-ECR)","Only if the applicant claims non-ECR status and the category requires supporting proof.","Other","conditional"),("Old passport and relevant pages (for re-issue)","Only for re-issue / renewal cases.","Identity","conditional"),("Marriage certificate or Annexure J joint photo declaration","Only for relevant spouse-name addition cases described by Passport Seva.","Family","conditional"),("Divorce decree / death certificate / remarriage proof","Only for relevant spouse-name deletion or change cases.","Family","conditional"),("Original documents plus one set of self-attested photocopies","Passport Seva instructs applicants to bring originals and a photocopy set to PSK.","Other","required")]}
    ], "source": "https://services1.passportindia.gov.in/psp/docAdvisor/attachmentAdvFreshInp"},
    "senior-citizen-services": {"intro": "This catalogue entry is a directory, not one universal senior-citizen benefit. Maharashtra lists a separate Senior Citizen Certificate service. The list below is a basic preparation guide only; pension, health and travel schemes have separate eligibility and document rules.", "items": [
        ("Age / date-of-birth proof", "Prepare an accepted proof establishing the applicant's age; exact options depend on the specific service.", "Age", "prepare"),
        ("Identity proof", "Prepare a government identity proof accepted by the relevant service.", "Identity", "prepare"),
        ("Residence proof", "Prepare proof of Maharashtra / local residence if the selected service requires it.", "Address", "conditional"),
        ("Bank account details", "Required only for benefits paid by direct bank transfer, such as applicable pension schemes.", "Income & finance", "conditional"),
        ("Income certificate", "Required only for income-tested pension / welfare schemes.", "Income & finance", "conditional"),
        ("Disability certificate / medical record", "Only when the selected benefit or application category asks for it.", "Health", "conditional"),
        ("Photograph and application declaration", "Only where the specific service form requests them.", "Photo & signature", "conditional")
    ], "source": "https://aaplesarkar.mahaonline.gov.in/en/CommonForm/CitizenServices_RTS"}
}


# Individual, clearly-labelled starter checklists for the newly added schemes.
# These are preparation prompts, not a claim that every item is mandatory in every case.
for _row in SERVICE_SEEDS:
    _slug, _title, _category, _summary, _eligibility, _documents, _steps, _url, _region = _row
    if _slug not in DOCUMENT_GUIDES:
        _doc_names = [part.strip() for part in _documents.split("|") if part.strip()]
        DOCUMENT_GUIDES[_slug] = {
            "intro": "Starter checklist: these are commonly relevant records to prepare, not a universal mandatory list. The exact documents depend on the applicant, benefit component and current government instructions. Confirm the live checklist before applying.",
            "groups": [{
                "label": "Documents to prepare — confirm which apply to your case",
                "mode": "individual",
                "items": [(name, "Prepare this only if requested or applicable to your applicant category and selected benefit. Confirm with the official authority.", "Supporting document", "prepare") for name in _doc_names]
            }],
            "source": _url
        }



def get_document_guide(slug, track=None):
    guide = DOCUMENT_GUIDES.get(slug, {})
    if slug == "mahadbt-scholarships":
        chosen = guide.get("tracks", {}).get(track or "")
        if chosen:
            return {"intro": guide["intro"], "items": chosen["items"], "source": chosen["source"], "track_label": chosen["label"], "tracks": guide["tracks"]}
        return {"intro": guide["intro"], "items": [], "source": None, "tracks": guide.get("tracks", {})}
    return guide

def get_db():
    if "db" not in g:
        if DATABASE_URL:
            g.db = PostgresConnection(DATABASE_URL)
        else:
            g.db = sqlite3.connect(DATABASE)
            g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None: db.close()

def init_db():
    if DATABASE_URL:
        db = PostgresConnection(DATABASE_URL)
        db.execute("""CREATE TABLE IF NOT EXISTS users (id BIGSERIAL PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("""CREATE TABLE IF NOT EXISTS services (id BIGSERIAL PRIMARY KEY, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL, category TEXT NOT NULL, summary TEXT NOT NULL, eligibility TEXT NOT NULL, documents TEXT NOT NULL, steps TEXT NOT NULL, official_url TEXT NOT NULL, region TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    else:
        db = sqlite3.connect(DATABASE)
        db.execute("""CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("""CREATE TABLE IF NOT EXISTS services (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, title TEXT NOT NULL, category TEXT NOT NULL, summary TEXT NOT NULL, eligibility TEXT NOT NULL, documents TEXT NOT NULL, steps TEXT NOT NULL, official_url TEXT NOT NULL, region TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    # Seed newly added catalogue entries on existing deployments too, without overwriting
    # existing user data or edited service records.
    if DATABASE_URL:
        for seed in SERVICE_SEEDS:
            db.execute("INSERT INTO services (slug,title,category,summary,eligibility,documents,steps,official_url,region) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (slug) DO NOTHING", seed)
    else:
        for seed in SERVICE_SEEDS:
            db.execute("INSERT OR IGNORE INTO services (slug,title,category,summary,eligibility,documents,steps,official_url,region) VALUES (?,?,?,?,?,?,?,?,?)", seed)
    for slug, (documents, source_url) in OFFICIAL_DOCUMENT_UPDATES.items():
        db.execute("UPDATE services SET documents=?, updated_at=CURRENT_TIMESTAMP WHERE slug=?", (documents, slug))
    db.commit(); db.close()

# Initialise the database on import as well, so WSGI hosts (for example Gunicorn) are ready.
init_db()

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to open your dashboard.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def home(): return render_template("index.html")

@app.route("/services")
def services():
    query = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()
    sql = "SELECT * FROM services WHERE 1=1"; params=[]
    if query:
        like=f"%{query}%"; sql += " AND (title LIKE ? OR summary LIKE ? OR category LIKE ? OR eligibility LIKE ?)"; params += [like,like,like,like]
    if category:
        sql += " AND category = ?"; params.append(category)
    sql += " ORDER BY category, title"
    rows=get_db().execute(sql,params).fetchall()
    categories=[r[0] for r in get_db().execute("SELECT DISTINCT category FROM services ORDER BY category").fetchall()]
    return render_template("services.html", services=rows, categories=categories, query=query, selected_category=category)

@app.route("/services/<slug>")
def service_detail(slug):
    service=get_db().execute("SELECT * FROM services WHERE slug=?",(slug,)).fetchone()
    if service is None: abort(404)
    guide = get_document_guide(slug)
    return render_template("service_detail.html", service=service, document_guide=guide, document_items=[x.strip() for x in service["documents"].split(";")], step_items=[x.strip() for x in re.split(r"(?<=\.)\s+(?=\d+\.)", service["steps"]) if x.strip()])

@app.route("/checklist", methods=["GET"])
def document_checklist():
    """Build a structured, source-labelled document checklist."""
    selected_slug = request.args.get("service", "").strip()[:100]
    selected_track = request.args.get("track", "").strip()[:100]
    services = get_db().execute("SELECT slug,title,category,official_url,documents,eligibility FROM services ORDER BY category,title").fetchall()
    selected = None
    document_items = []
    guide = {}
    if selected_slug:
        selected = get_db().execute("SELECT * FROM services WHERE slug=?", (selected_slug,)).fetchone()
        if selected is None:
            abort(404)
        guide = get_document_guide(selected_slug, selected_track)
        for group in guide.get("groups", []):
            for name, reason, category, status in group.get("items", []):
                document_items.append({"name": name, "reason": reason, "category": category, "status": status, "group": group["label"], "mode": group.get("mode", "individual")})
        for name, reason, category, status in guide.get("items", []):
            document_items.append({"name": name, "reason": reason, "category": category, "status": status, "group": "Documents and details", "mode": "individual"})
    source_url = guide.get("source") or (selected["official_url"] if selected else None)
    source_verified = bool(guide.get("source") or guide.get("tracks")) if selected else False
    return render_template("checklist.html", services=services, selected=selected, document_items=document_items, source_url=source_url, source_verified=source_verified, document_guide=guide, selected_track=selected_track)


def checklist_category(document_name):
    text = document_name.lower()
    if any(w in text for w in ("identity", "aadhaar", "aadhar", "pan", "voter")): return "Identity"
    if any(w in text for w in ("address", "residence", "domicile", "utility", "ration")): return "Address & family"
    if any(w in text for w in ("income", "salary", "employer", "bank", "tax", "itr")): return "Income & finance"
    if any(w in text for w in ("marksheet", "education", "admission", "bonafide", "course", "school", "college")): return "Education"
    if any(w in text for w in ("caste", "category", "tribe")): return "Category"
    if any(w in text for w in ("land", "farmer", "occupation", "work")): return "Occupation & land"
    if any(w in text for w in ("photo", "signature")): return "Photo & signature"
    if any(w in text for w in ("declaration", "affidavit", "undertaking")): return "Declaration"
    return "Other"

def checklist_reason(document_name):
    text = document_name.lower()
    if any(word in text for word in ("identity", "aadhaar", "aadhar", "voter", "pan card")):
        return "May help the authority verify the applicant’s identity."
    if any(word in text for word in ("address", "residence", "domicile", "utility bill")):
        return "May help establish the address or residence details relevant to the service."
    if any(word in text for word in ("income", "salary", "employer", "bank statement", "tax", "itr")):
        return "May help support income or financial information, where the service asks for it."
    if any(word in text for word in ("marksheet", "education", "admission", "bonafide", "course")):
        return "May help verify education, admission or course details."
    if any(word in text for word in ("caste", "category", "family", "ration")):
        return "May help verify family or category-related details, where applicable."
    if any(word in text for word in ("land", "farmer", "occupation")):
        return "May help support landholding or occupation details, where relevant."
    if any(word in text for word in ("declaration", "affidavit", "self-declaration")):
        return "A declaration may be requested to confirm information provided in the application."
    return "May support the information entered in the application. Check the official service list for the exact purpose and format."

@app.route("/assistant")
def assistant():
    return render_template("assistant.html")

@app.route("/api/translate", methods=["POST"])
def api_translate():
    """Translate visible page text in batches; the API key stays on the server."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return jsonify({"error": "Translation service is not configured."}), 503
    payload = request.get_json(silent=True) or {}
    language = str(payload.get("language", "")).lower()
    language_name = {"hi": "Hindi", "mr": "Marathi"}.get(language)
    texts = payload.get("texts")
    if not language_name or not isinstance(texts, list) or len(texts) > 180:
        return jsonify({"error": "Invalid translation request."}), 400
    clean = [str(x)[:500] for x in texts if isinstance(x, str)]
    if len(clean) != len(texts) or sum(len(x) for x in clean) > 18000:
        return jsonify({"error": "Translation batch is too large."}), 400
    if not clean:
        return jsonify({"translations": []})
    now = int(time.time())
    recent = [stamp for stamp in session.get("translation_request_times", []) if now - int(stamp) < 60]
    if len(recent) >= 6:
        return jsonify({"error": "Please wait before requesting another page translation."}), 429
    recent.append(now)
    session["translation_request_times"] = recent
    try:
        client = Groq(api_key=api_key, timeout=35.0, max_retries=1)
        result = client.chat.completions.create(
            model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=[
                {"role": "system", "content": f"Translate each input string into natural, simple {language_name} for an Indian public-service website. Preserve names, numbers, URLs, symbols and HTML-like placeholders exactly. Return only a JSON object with a translations array in the same order and same length. Do not explain."},
                {"role": "user", "content": json.dumps({"texts": clean}, ensure_ascii=False)}
            ],
            temperature=0.1,
            max_tokens=min(6000, 100 + len(clean) * 55),
            response_format={"type": "json_object"}
        )
        parsed = json.loads(result.choices[0].message.content or "{}")
        translations = parsed.get("translations", [])
        if not isinstance(translations, list) or len(translations) != len(clean):
            return jsonify({"error": "Translation response was incomplete."}), 502
        return jsonify({"translations": [str(x)[:700] for x in translations]})
    except Exception:
        app.logger.exception("Page translation failed")
        return jsonify({"error": "Page translation is temporarily unavailable."}), 502

@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Server-side Groq chat endpoint. The API key is never sent to the browser."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return jsonify({"error": "The AI assistant is not configured yet. Add GROQ_API_KEY to your local .env file and restart the app."}), 503

    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()
    language = str(payload.get("language", "en")).lower()
    language_name = {"en": "English", "hi": "Hindi", "mr": "Marathi"}.get(language, "English")
    if not message:
        return jsonify({"error": "Please type a question first."}), 400
    if len(message) > 1200:
        return jsonify({"error": "Please keep each message under 1,200 characters."}), 400

    # Small per-session guard against accidental rapid repeated requests.
    now = int(time.time())
    recent = [stamp for stamp in session.get("chat_request_times", []) if now - int(stamp) < 60]
    if len(recent) >= 10:
        return jsonify({"error": "Please wait a moment before sending more questions."}), 429
    recent.append(now)
    session["chat_request_times"] = recent

    # Keep only a short, validated conversation window.
    history = payload.get("history", [])
    messages = []
    if isinstance(history, list):
        for item in history[-8:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and 0 < len(content) <= 1200:
                # Keep a valid alternating conversation and never accept the
                # current question again as prior history.
                if content.strip() == message and role == "user":
                    continue
                if messages and messages[-1]["role"] == role:
                    continue
                messages.append({"role": role, "content": content.strip()})

    # Retrieve relevant service guides from the Stage 3 SQLite catalogue.
    terms = [t for t in re.findall(r"[a-zA-Z]{3,}", message.lower())[:8]]
    guide_rows = []
    if terms:
        clauses=[]; params=[]
        for term in terms:
            clauses.append("(lower(title) LIKE ? OR lower(summary) LIKE ? OR lower(category) LIKE ? OR lower(eligibility) LIKE ?)")
            like=f"%{term}%"; params.extend([like,like,like,like])
        guide_rows = get_db().execute("SELECT title,summary,eligibility,documents,steps,official_url,region FROM services WHERE " + " OR ".join(clauses) + " LIMIT 3", params).fetchall()

    guide_context = "\n\n".join(
        f"Guide: {r['title']} ({r['region']})\nSummary: {r['summary']}\nEligibility overview: {r['eligibility']}\nIndicative documents: {r['documents']}\nTypical steps: {r['steps']}\nOfficial portal: {r['official_url']}"
        for r in guide_rows
    ) or "No directly matching guide was found in the local service catalogue."

    system_prompt = """You are FORMHELP AI, a careful public-service information assistant for people in India. Explain government forms, schemes, certificates, eligibility and application steps in simple, respectful language. You may answer in English, Hindi or Marathi based on the user's language.

ACCURACY RULES:
- Treat the supplied local guide context as the only verified project-specific catalogue information. It may be indicative, incomplete or outdated; never present it as a final official requirement.
- If a detail, deadline, fee, eligibility rule, document requirement or current status is not in the context, say you cannot confirm it and direct the user to the official portal/authority. Do not invent form numbers, dates, fees, eligibility or URLs.
- Clearly distinguish general explanation from confirmed information. Use short steps and useful headings.
- If a question is outside Indian public services, briefly say what FORMHELP AI is designed to help with and still answer simple general clarification when safe.
- Never ask the user to share Aadhaar numbers, OTPs, passwords, full bank details, or scans of identity documents. If they share such data, tell them not to post it and do not repeat it.
- Do not claim to submit applications, check private application status, or contact government departments.
- Answer ONLY the latest user question. Do not print, quote, list, or repeat previous user messages or previous assistant answers as part of the new answer.
- Use earlier conversation only when it is genuinely needed to understand a follow-up such as “that scheme” or “what about its documents”.
- For a new, unrelated question, treat it as a fresh topic and answer it directly without summarizing earlier topics.
- Never output a transcript, conversation log, or combined list of all previous messages unless the user explicitly asks for a conversation summary.
- End relevant answers with a reminder to verify the latest instructions on the official government portal.

LOCAL SERVICE CATALOGUE CONTEXT:
""" + guide_context

    system_prompt += f"\n\nRESPONSE LANGUAGE: Reply in {language_name}. Keep the explanation natural, clear and simple. Do not switch languages unless the user explicitly asks."
    messages = [{"role": "system", "content": system_prompt}] + messages[-8:] + [{"role": "user", "content": message}]
    try:
        client = Groq(api_key=api_key, timeout=35.0, max_retries=1)
        completion = client.chat.completions.create(
            model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=messages,
            temperature=0.3,
            max_tokens=3000,
        )
        answer = (completion.choices[0].message.content or "").strip()
        if not answer:
            return jsonify({"error": "I couldn't prepare an answer just now. Please try again."}), 502
        return jsonify({"answer": answer, "sources": [{"title": r["title"], "url": r["official_url"]} for r in guide_rows]})
    except GroqError:
        app.logger.exception("Groq API request failed")
        return jsonify({"error": "The AI service could not complete that request. Check your API key, model setting and internet connection, then try again."}), 502
    except Exception:
        app.logger.exception("Unexpected assistant error")
        return jsonify({"error": "Something went wrong while preparing the answer. Please try again."}), 500

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(full_name) < 2 or len(full_name) > 80:
            flash("Enter a name between 2 and 80 characters.", "error")
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
        elif password != confirm:
            flash("The passwords do not match.", "error")
        else:
            try:
                cursor = get_db().execute(
                    "INSERT INTO users (full_name,email,password_hash) VALUES (?,?,?) RETURNING id",
                    (full_name, email, generate_password_hash(password)),
                )
                get_db().commit()
                session.clear()
                session["user_id"] = cursor.fetchone()["id"]
                session["user_name"] = full_name
                flash("Your account has been created.", "success")
                return redirect(url_for("dashboard"))
            except (sqlite3.IntegrityError, PostgresIntegrityError):
                flash("An account with that email already exists. Please sign in.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            flash("Welcome back! You are signed in.", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")

@app.route("/dashboard")
@login_required
def dashboard():
    user=get_db().execute("SELECT full_name,email,created_at FROM users WHERE id=?",(session["user_id"],)).fetchone()
    if user is None: session.clear(); flash("Please sign in again.","info"); return redirect(url_for("login"))
    return render_template("dashboard.html",user=user)

@app.route("/logout",methods=["POST"])
@login_required
def logout(): session.clear(); flash("You have been signed out.","success"); return redirect(url_for("home"))

@app.errorhandler(404)
def not_found(_error): return render_template("404.html"),404

if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1")
