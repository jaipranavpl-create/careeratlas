"""
CareerAtlas evaluation dataset — 36 SYNTHETIC resumes with hand-written ground truth.

Provenance: every resume below is fictional and was written for this evaluation.
No real person's data is used. Names, phone numbers and e-mails are invented
(example.com / 9xxxx placeholders).

Ground-truth conventions (labels were written by reading the text, not by running the parser):
  skills            canonical CareerAtlas taxonomy names a human reader would extract
  untracked_skills  skills clearly present but with no taxonomy equivalent (reported, not scored)
  degrees           CareerAtlas degree ids for qualifications the person HOLDS or is completing
  years             total employment duration in years incl. internships, reference date 2026-12
                    ("Present" = Dec 2026); year-only ranges count Jan..Dec
  jobs              (title, company) for each employment entry
  certifications    certification names as written
  relevant_roles    CareerAtlas private role titles a careers adviser would consider a good fit
  govt              hand-applied official eligibility for selected notifications
                    (qualification level / required degree + age limit with OBC+3, SC/ST+5,
                    PwBD+10 relaxation unless the notification allows none). True = eligible.
"""

RESUMES = [
# ---------------------------------------------------------------- software
{
"id": "r01", "format": "txt",
"text": """Arjun Mehta
arjun.mehta@example.com | +91 98450 11201 | Bengaluru
Age: 22 | Category: OBC

EDUCATION
B.Tech in Computer Science and Engineering, RV College of Engineering, 2026, CGPA 8.4
Class 12 (PCM), Kendriya Vidyalaya, 2022, 91%

EXPERIENCE
Software Engineering Intern, Zoho Corporation
May 2025 - Jul 2025
- Built REST APIs in Python and Flask for an internal ticketing tool
- Wrote unit tests and fixed bugs reported in Jira

SKILLS
Python, Java, Flask, SQL, MySQL, Git, Data Structures, HTML, CSS, JavaScript

CERTIFICATIONS
NPTEL - Programming in Java (Elite)
""",
"gt": {"skills": ["python", "java", "flask", "sql", "mysql", "git", "data structures", "html", "css", "javascript", "rest api", "jira"],
       "untracked_skills": [], "degrees": ["btech_cse", "12th_sci"], "years": 0.2, "age": 22, "category": "OBC",
       "jobs": [["Software Engineering Intern", "Zoho Corporation"]],
       "certifications": ["NPTEL - Programming in Java (Elite)"],
       "relevant_roles": ["Software Engineer Intern", "Associate Software Engineer", "Software Development Engineer (SDE-1)", "Backend Developer", "Java Developer", "QA / Test Engineer", "Frontend Developer"],
       "govt": {"g7": True, "g14": True, "g27": True, "g2": False, "g5": False, "g29": False}},
},
{
"id": "r02", "format": "docx",
"text": """PRIYA NAIR
Backend Developer
priya.nair@example.com · 9845022334 · Kochi

Professional Summary
Backend developer with 3 years of experience building scalable services with Node.js and PostgreSQL.

Work Experience
Backend Developer at Freshworks Technologies Pvt Ltd
Jun 2023 – Present
• Designed microservices in Node.js and Express; deployed on AWS with Docker
• Reduced API latency by 35% through PostgreSQL query tuning
Associate Software Engineer | UST Global
Aug 2022 – May 2023
• Maintained React dashboards and REST APIs

Education
B.Tech, Information Technology — Govt. Engineering College Thrissur, 2022

Skills: Node.js, Express, TypeScript, PostgreSQL, MongoDB, Docker, AWS, React, Git, CI/CD, Agile
""",
"gt": {"skills": ["node.js", "express", "typescript", "postgresql", "mongodb", "docker", "aws", "react", "git", "ci/cd", "agile", "rest api"],
       "untracked_skills": ["microservices"], "degrees": ["btech_it"], "years": 4.3, "age": None, "category": "General",
       "jobs": [["Backend Developer", "Freshworks Technologies Pvt Ltd"], ["Associate Software Engineer", "UST Global"]],
       "certifications": [],
       "relevant_roles": ["Backend Developer", "Full Stack Developer", "Senior Software Engineer", "Software Development Engineer (SDE-1)", "DevOps Engineer", "Cloud Engineer", "Associate Software Engineer"],
       "govt": {}},
},
{
"id": "r03", "format": "pdf",
"text": """Rahul Verma
Senior Software Engineer | Java | Spring Boot | Microservices
rahul.verma@example.com | +91-99001-23456 | Pune

EXPERIENCE
Infosys Ltd | Senior Systems Engineer | 01/2019 - 12/2021
- Developed Spring Boot services for a banking client; Oracle and MySQL databases
Persistent Systems — Lead Software Engineer — 01/2022 - Present
- Lead a team of 6 engineers; Kubernetes, Jenkins CI/CD, Kafka
- Conducted system design reviews and mentored juniors

EDUCATION
B.E. Computer Engineering, Pune University, 2018

TECHNICAL SKILLS
Java, Spring Boot, Microservices, Kafka, Kubernetes, Docker, MySQL, Jenkins, System Design, Linux, Git

CERTIFICATIONS
Oracle Certified Professional, Java SE 11 Developer
Certified Kubernetes Application Developer (CKAD)
""",
"gt": {"skills": ["java", "spring boot", "kubernetes", "docker", "mysql", "system design", "linux", "git", "ci/cd", "team management"],
       "untracked_skills": ["microservices", "kafka", "jenkins", "oracle"], "degrees": ["btech_cse"], "years": 7.8, "age": None, "category": "General",
       "jobs": [["Senior Systems Engineer", "Infosys Ltd"], ["Lead Software Engineer", "Persistent Systems"]],
       "certifications": ["Oracle Certified Professional, Java SE 11 Developer", "Certified Kubernetes Application Developer (CKAD)"],
       "relevant_roles": ["Senior Software Engineer", "Tech Lead", "Java Developer", "Backend Developer", "Full Stack Developer", "Solutions / Cloud Architect", "Engineering Manager"],
       "govt": {}},
},
{
"id": "r04", "format": "txt",
"text": """Sneha Kulkarni
sneha.k@example.com | 9822011122 | Mumbai

Frontend Developer with 2+ years of experience in React and TypeScript.

Employment History
Frontend Developer, Razorpay Software Pvt Ltd, Mar 2024 - Present
UI Developer Intern, Tata Consultancy Services, Jan 2023 - Jun 2023

Education
BCA, Mumbai University, 2023

Key Skills
React, Redux, TypeScript, JavaScript, HTML5, CSS3, Tailwind, Figma, Jest, Git, REST APIs
""",
"gt": {"skills": ["react", "typescript", "javascript", "html", "css", "figma", "git", "rest api"],
       "untracked_skills": ["jest"], "degrees": ["bca"], "years": 3.2, "age": None, "category": "General",
       "jobs": [["Frontend Developer", "Razorpay Software Pvt Ltd"], ["UI Developer Intern", "Tata Consultancy Services"]],
       "certifications": [],
       "relevant_roles": ["Frontend Developer", "Full Stack Developer", "Associate Software Engineer", "Software Development Engineer (SDE-1)", "UI/UX Designer", "Mobile App Developer"],
       "govt": {}},
},
{
"id": "r05", "format": "docx",
"text": """Mohammed Irfan
DevOps Engineer
irfan.devops@example.com | +91 90080 55667 | Hyderabad

PROFESSIONAL EXPERIENCE
DevOps Engineer
Deloitte Consulting India | July 2022 - Present
- Built CI/CD pipelines with GitHub Actions and Jenkins
- Managed AWS and Azure infrastructure with Terraform
System Administrator
HCL Technologies | June 2020 - June 2022
- Linux server administration and networking

EDUCATION
B.Sc Computer Science, Osmania University, 2020

SKILLS
AWS, Azure, Terraform, Docker, Kubernetes, Linux, Bash, Python, CI/CD, Networking, Git

CERTIFICATIONS
AWS Certified Solutions Architect – Associate
HashiCorp Certified: Terraform Associate
""",
"gt": {"skills": ["aws", "azure", "terraform", "docker", "kubernetes", "linux", "python", "ci/cd", "networking", "git"],
       "untracked_skills": ["bash", "jenkins", "github actions"], "degrees": ["bsc_cs"], "years": 6.4, "age": None, "category": "General",
       "jobs": [["DevOps Engineer", "Deloitte Consulting India"], ["System Administrator", "HCL Technologies"]],
       "certifications": ["AWS Certified Solutions Architect – Associate", "HashiCorp Certified: Terraform Associate"],
       "relevant_roles": ["DevOps Engineer", "Cloud Engineer", "Solutions / Cloud Architect", "Backend Developer", "Cybersecurity Analyst"],
       "govt": {}},
},
{
"id": "r06", "format": "txt",
"text": """Kavya Reddy
QA Engineer
kavya.qa@example.com | 9000112233

Experience
QA Engineer at Cognizant Technology Solutions (Aug 2021 - Present)
- Selenium WebDriver automation with Java and TestNG
- API testing using Postman; defect tracking in JIRA
- Manual testing of web and mobile apps

Education
B.Tech (ECE), JNTU Hyderabad, 2021

Skills
Selenium, Java, Manual Testing, Automation Testing, Postman, API Testing, JIRA, SQL, Agile

Certifications
ISTQB Certified Tester Foundation Level
""",
"gt": {"skills": ["selenium", "java", "manual testing", "automation testing", "api testing", "jira", "sql", "agile"],
       "untracked_skills": ["testng", "postman"], "degrees": ["btech_ece"], "years": 5.3, "age": None, "category": "General",
       "jobs": [["QA Engineer", "Cognizant Technology Solutions"]],
       "certifications": ["ISTQB Certified Tester Foundation Level"],
       "relevant_roles": ["QA / Test Engineer", "Associate Software Engineer", "Software Development Engineer (SDE-1)", "Java Developer"],
       "govt": {}},
},
{
"id": "r07", "format": "pdf",
"text": """Aditya Rao
Android & Flutter developer
aditya.rao@example.com

WORK HISTORY
2021 - 2023  Mobile App Developer, Ola Electric
2023 - Present  Senior Mobile Engineer, PhonePe Pvt Ltd

EDUCATION
MCA, VIT Vellore, 2021
BCA, Christ University, 2019

SKILLS
Kotlin, Android, Flutter, Dart, Firebase, Java, Git, REST API
""",
"gt": {"skills": ["kotlin", "android", "flutter", "java", "git", "rest api"],
       "untracked_skills": ["dart", "firebase"], "degrees": ["mca", "bca"], "years": 5.9, "age": None, "category": "General",
       "jobs": [["Mobile App Developer", "Ola Electric"], ["Senior Mobile Engineer", "PhonePe Pvt Ltd"]],
       "certifications": [],
       "relevant_roles": ["Mobile App Developer", "Senior Software Engineer", "Full Stack Developer", "Tech Lead"],
       "govt": {}},
},
# ------------------------------------------------------------- data & AI
{
"id": "r08", "format": "docx",
"text": """Ananya Iyer
Data Scientist
ananya.iyer@example.com | +91 97890 33445 | Chennai

Experience
Data Scientist at Fractal Analytics (Feb 2022 – Present)
• Built churn prediction models with scikit-learn and XGBoost
• Deployed NLP classifiers using TensorFlow and FastAPI
Data Analyst, Mu Sigma, Jul 2020 – Jan 2022
• SQL, Excel and Tableau dashboards for retail clients

Education
M.Sc Statistics, Madras Christian College, 2020
B.Sc Mathematics, Loyola College, 2018

Skills
Python, R, SQL, Pandas, Scikit-learn, TensorFlow, Machine Learning, Deep Learning, NLP, Statistics, Tableau, Excel

Certifications
Google Data Analytics Professional Certificate
""",
"gt": {"skills": ["python", "r", "sql", "pandas", "scikit-learn", "tensorflow", "machine learning", "deep learning", "nlp", "statistics", "tableau", "excel", "fastapi"],
       "untracked_skills": ["xgboost"], "degrees": ["msc", "bsc"], "years": 6.3, "age": None, "category": "General",
       "jobs": [["Data Scientist", "Fractal Analytics"], ["Data Analyst", "Mu Sigma"]],
       "certifications": ["Google Data Analytics Professional Certificate"],
       "relevant_roles": ["Data Scientist", "Senior Data Scientist", "Machine Learning Engineer", "NLP / Generative AI Engineer", "Data Analyst", "Business Intelligence Developer", "Data Engineer"],
       "govt": {}},
},
{
"id": "r09", "format": "txt",
"text": """Rohit Sharma
Data Analyst (Fresher)
rohit.s@example.com | 8800123456 | Delhi
DOB: 14/03/2003 | Category: SC

Education
B.Com (Hons), Shri Ram College of Commerce, Delhi University, 2024
Class XII Commerce, CBSE, 2021

Internship
Data Analytics Intern, KPMG India, Jan 2024 - Apr 2024
- Cleaned survey data in Excel and built Power BI reports

Skills
Excel, Power BI, SQL, Python (basic), Data Analysis, Statistics, Communication
""",
"gt": {"skills": ["excel", "power bi", "sql", "python", "data analysis", "statistics", "communication"],
       "untracked_skills": [], "degrees": ["bcom", "12th_com"], "years": 0.25, "age": 23, "category": "SC",
       "jobs": [["Data Analytics Intern", "KPMG India"]],
       "certifications": [],
       "relevant_roles": ["Data Analyst", "Business Analyst", "Financial Analyst", "Accountant", "Audit Associate", "Business Intelligence Developer"],
       "govt": {"g7": True, "g12": True, "g45": True, "g42": True, "g16": True, "g14": False, "g29": False}},
},
{
"id": "r10", "format": "pdf",
"text": """Dr. Meera Krishnan
Machine Learning Researcher
meera.k@example.com

Research Experience
Postdoctoral Research Fellow, Indian Institute of Science, Bangalore, Sep 2023 - Present
Research Intern, Microsoft Research India, May 2021 - Aug 2021

Education
Ph.D. in Computer Science, IIT Madras, 2023
M.Tech Computer Science, IIT Madras, 2018
B.Tech Computer Science and Engineering, NIT Trichy, 2016

Skills
PyTorch, Deep Learning, Computer Vision, NLP, Python, Research, Machine Learning, Generative AI

Publications
5 papers at CVPR, NeurIPS and ACL
""",
"gt": {"skills": ["pytorch", "deep learning", "computer vision", "nlp", "python", "research", "machine learning", "generative ai"],
       "untracked_skills": [], "degrees": ["phd", "mtech", "btech_cse"], "years": 3.5, "age": None, "category": "General",
       "jobs": [["Postdoctoral Research Fellow", "Indian Institute of Science"], ["Research Intern", "Microsoft Research India"]],
       "certifications": [],
       "relevant_roles": ["Machine Learning Engineer", "NLP / Generative AI Engineer", "Data Scientist", "Senior Data Scientist", "Head of AI / Analytics"],
       "govt": {}},
},
{
"id": "r11", "format": "txt",
"text": """Vikram Singh
Data Engineer | Spark | Airflow | GCP
vikram.de@example.com | 9811987654

Professional Experience:
Data Engineer — Swiggy (Bundl Technologies Pvt Ltd) — Apr 2021 to Present
Built batch and streaming pipelines with Apache Spark, Airflow and BigQuery on GCP.
ETL Developer — Wipro Ltd — Jul 2019 to Mar 2021

Education:
B.Tech Electronics & Communication Engineering, Amity University, 2019

Skills: Python, SQL, Spark, Big Data, GCP, Airflow, Docker, Git, Data Analysis
""",
"gt": {"skills": ["python", "sql", "big data", "gcp", "docker", "git", "data analysis"],
       "untracked_skills": ["spark", "airflow", "bigquery", "etl"], "degrees": ["btech_ece"], "years": 7.3, "age": None, "category": "General",
       "jobs": [["Data Engineer", "Bundl Technologies Pvt Ltd"], ["ETL Developer", "Wipro Ltd"]],
       "certifications": [],
       "relevant_roles": ["Data Engineer", "Data Scientist", "Business Intelligence Developer", "Cloud Engineer", "Data Analyst", "Backend Developer"],
       "govt": {}},
},
# --------------------------------------------------- core engineering
{
"id": "r12", "format": "docx",
"text": """Suresh Patil
Mechanical Design Engineer
suresh.patil@example.com | 9765432100 | Nashik

WORK EXPERIENCE
Design Engineer, Mahindra & Mahindra Ltd, Jan 2021 - Present
- 3D modelling in SolidWorks and CATIA for tractor sub-assemblies
- FEA validation in ANSYS
Graduate Engineer Trainee, Bharat Forge Ltd, Jul 2019 - Dec 2020

EDUCATION
B.E. Mechanical Engineering, COEP Pune, 2019

SKILLS
AutoCAD, SolidWorks, CATIA, ANSYS, GD&T, Manufacturing, Quality Control, Lean Six Sigma

CERTIFICATIONS
Certified SolidWorks Professional (CSWP)
Six Sigma Green Belt
""",
"gt": {"skills": ["autocad", "solidworks", "catia", "ansys", "manufacturing", "quality control", "lean six sigma"],
       "untracked_skills": ["gd&t", "fea"], "degrees": ["btech_mech"], "years": 7.3, "age": None, "category": "General",
       "jobs": [["Design Engineer", "Mahindra & Mahindra Ltd"], ["Graduate Engineer Trainee", "Bharat Forge Ltd"]],
       "certifications": ["Certified SolidWorks Professional (CSWP)", "Six Sigma Green Belt"],
       "relevant_roles": ["Design Engineer (CAD)", "Production / Quality Engineer", "Graduate Engineer Trainee (Mechanical)", "Plant Manager"],
       "govt": {}},
},
{
"id": "r13", "format": "txt",
"text": """Pooja Yadav
Civil Engineer (Fresher)
pooja.y@example.com | 9988776655 | Lucknow
Date of Birth: 02-08-2001 | Category: OBC

Education
B.Tech Civil Engineering, AKTU Lucknow, 2023, 78%
Intermediate (PCM), UP Board, 2019

Internship
Site Engineering Intern, Larsen & Toubro Construction, Jun 2022 - Jul 2022

Skills
AutoCAD, STAAD Pro, Revit, Estimation, Surveying, Site Supervision, MS Excel
""",
"gt": {"skills": ["autocad", "staad pro", "revit", "estimation", "surveying", "site supervision", "excel"],
       "untracked_skills": [], "degrees": ["btech_civil", "12th_sci"], "years": 0.1, "age": 25, "category": "OBC",
       "jobs": [["Site Engineering Intern", "Larsen & Toubro Construction"]],
       "certifications": [],
       "relevant_roles": ["Civil Site Engineer", "Structural Engineer", "Design Engineer (CAD)"],
       "govt": {"g2": True, "g10": True, "g24": True, "g28": True, "g7": True, "g14": False, "g5": False}},
},
{
"id": "r14", "format": "pdf",
"text": """Karthik Subramanian
Embedded Systems Engineer
karthik.s@example.com | 9443322110

Experience
Embedded Software Engineer, Bosch Global Software Technologies, Oct 2022 - Present
Firmware for automotive ECUs in Embedded C; CAN protocol; microcontrollers (STM32)
Junior Engineer - Electronics, Tata Elxsi, Jul 2021 - Sep 2022

Education
B.E. Electronics and Communication Engineering, PSG College of Technology, 2021

Skills
Embedded C, C, C++, Microcontrollers, IoT, PCB Design, MATLAB, Circuit Design, Linux
""",
"gt": {"skills": ["embedded c", "c", "c++", "microcontrollers", "iot", "pcb design", "matlab", "circuit design", "linux"],
       "untracked_skills": ["can protocol"], "degrees": ["btech_ece"], "years": 5.3, "age": None, "category": "General",
       "jobs": [["Embedded Software Engineer", "Bosch Global Software Technologies"], ["Junior Engineer - Electronics", "Tata Elxsi"]],
       "certifications": [],
       "relevant_roles": ["Embedded Systems Engineer", "VLSI Design Engineer", "Electrical Engineer"],
       "govt": {}},
},
{
"id": "r15", "format": "txt",
"text": """Ramesh Kumar
ITI Electrician
ramesh.kumar@example.com | 9123456780 | Patna
Age: 21  Category: SC

Qualifications
ITI (Electrician trade), Government ITI Patna, 2024
SSLC / Class 10, Bihar Board, 2021

Apprenticeship
Apprentice Electrician, NTPC Barh, Aug 2024 - Jul 2025

Skills
Electrical wiring, Motor winding, PLC basics, Safety procedures, Hindi
""",
"gt": {"skills": ["plc", "hindi"],
       "untracked_skills": ["electrical wiring", "motor winding", "safety procedures"], "degrees": ["iti", "10th"], "years": 0.9, "age": 21, "category": "SC",
       "jobs": [["Apprentice Electrician", "NTPC Barh"]],
       "certifications": [],
       "relevant_roles": ["Electrical Engineer", "Production / Quality Engineer"],
       "govt": {"g23": True, "g22": True, "g9": True, "g11": True, "g7": False, "g10": False}},
},
{
"id": "r16", "format": "docx",
"text": """Neha Joshi
Diploma Civil Engineer
neha.joshi@example.com | 9898989898 | Ahmedabad
Age: 24, Category: General

EDUCATION
Diploma in Civil Engineering, Government Polytechnic Ahmedabad, 2022
SSC (Class 10), GSEB, 2019

EXPERIENCE
Junior Site Supervisor, Adani Realty, 08/2022 - 06/2024

SKILLS
AutoCAD, Estimation, Surveying, Site Supervision, Quality Control
""",
"gt": {"skills": ["autocad", "estimation", "surveying", "site supervision", "quality control"],
       "untracked_skills": [], "degrees": ["diploma_eng", "10th"], "years": 1.8, "age": 24, "category": "General",
       "jobs": [["Junior Site Supervisor", "Adani Realty"]],
       "certifications": [],
       "relevant_roles": ["Civil Site Engineer"],
       "govt": {"g10": True, "g24": True, "g7": False, "g2": False}},
},
# -------------------------------------------------- business & finance
{
"id": "r17", "format": "pdf",
"text": """Aishwarya Menon, ACA
Chartered Accountant
aishwarya.ca@example.com | 9847001234

Experience
Audit Senior — Deloitte Haskins & Sells LLP — Sep 2022 – Present
Statutory audits, IFRS and Ind AS reporting, GST compliance
Articled Assistant, S.R. Batliboi & Co. LLP, Jan 2019 - Dec 2021

Education
Chartered Accountant (ICAI), 2022
B.Com, University of Kerala, 2018

Skills
Auditing, IFRS, GST, Taxation, Accounting, Financial Analysis, Excel, SAP, Tally
""",
"gt": {"skills": ["auditing", "ifrs", "gst", "taxation", "accounting", "financial analysis", "excel", "sap", "tally", "compliance"],
       "untracked_skills": ["ind as"], "degrees": ["ca", "bcom"], "years": 7.2, "age": None, "category": "General",
       "jobs": [["Audit Senior", "Deloitte Haskins & Sells LLP"], ["Articled Assistant", "S.R. Batliboi & Co. LLP"]],
       "certifications": [],
       "relevant_roles": ["Chartered Accountant", "Audit Associate", "Finance Manager", "Financial Analyst", "Accountant"],
       "govt": {}},
},
{
"id": "r18", "format": "txt",
"text": """Siddharth Bose
Financial Analyst
sid.bose@example.com | 9830098300 | Kolkata

Experience
Financial Analyst at ICICI Securities (2022 - Present)
Equity research, financial modelling and valuation
Investment Banking Intern, Avendus Capital, May 2021 - Jul 2021

Education
MBA (Finance), IIM Calcutta, 2022
B.Com, St. Xavier's College Kolkata, 2019

Skills: Financial Modeling, Financial Analysis, Excel, Valuation, Budgeting, Accounting, PowerPoint

Certifications
CFA Level II Candidate
""",
"gt": {"skills": ["financial modeling", "financial analysis", "excel", "budgeting", "accounting"],
       "untracked_skills": ["valuation", "equity research", "powerpoint"], "degrees": ["mba", "bcom"], "years": 5.1, "age": None, "category": "General",
       "jobs": [["Financial Analyst", "ICICI Securities"], ["Investment Banking Intern", "Avendus Capital"]],
       "certifications": ["CFA Level II Candidate"],
       "relevant_roles": ["Financial Analyst", "Investment Banking Analyst", "Finance Manager", "Management Consultant", "Relationship Manager (Banking)"],
       "govt": {}},
},
{
"id": "r19", "format": "docx",
"text": """Farhan Qureshi
Digital Marketing Executive
farhan.q@example.com | 9876501234

Experience
Digital Marketing Executive, Nykaa E-Retail Pvt Ltd, Apr 2023 - Present
- Ran SEO and Google Ads (SEM) campaigns; managed Instagram and LinkedIn
- Tracked conversions in Google Analytics
Content Marketing Intern, Zomato, Oct 2022 - Mar 2023

Education
BBA (Marketing), Symbiosis International University, 2023

Skills
SEO, SEM, Social Media Marketing, Content Marketing, Google Analytics, Digital Marketing, Canva, Content Writing
""",
"gt": {"skills": ["seo", "sem", "social media marketing", "content marketing", "google analytics", "digital marketing", "content writing"],
       "untracked_skills": ["canva"], "degrees": ["bba"], "years": 4.1, "age": None, "category": "General",
       "jobs": [["Digital Marketing Executive", "Nykaa E-Retail Pvt Ltd"], ["Content Marketing Intern", "Zomato"]],
       "certifications": [],
       "relevant_roles": ["Digital Marketing Executive", "Brand Manager", "Content Writer", "Marketing Manager", "Sales Executive"],
       "govt": {}},
},
{
"id": "r20", "format": "txt",
"text": """Lakshmi Prasad
HR Executive
lakshmi.hr@example.com | 9000099999 | Bengaluru

Work Experience
HR Executive — Talent Acquisition, Infosys BPM, Jun 2023 - Present
End-to-end recruitment, onboarding, payroll coordination
HR Intern, Biocon Ltd, Jan 2023 - May 2023

Education
MBA in Human Resources, Christ University, 2023
BA Psychology, Mount Carmel College, 2021

Skills
Recruitment, Payroll, Employee Relations, HR Analytics, Excel, Communication, Labour Law
""",
"gt": {"skills": ["recruitment", "payroll", "employee relations", "hr analytics", "excel", "communication", "labour law"],
       "untracked_skills": ["onboarding"], "degrees": ["mba", "ba"], "years": 3.8, "age": None, "category": "General",
       "jobs": [["HR Executive — Talent Acquisition", "Infosys BPM"], ["HR Intern", "Biocon Ltd"]],
       "certifications": [],
       "relevant_roles": ["HR Executive", "Talent Acquisition Specialist", "HR Manager"],
       "govt": {}},
},
{
"id": "r21", "format": "pdf",
"text": """Ajay Malhotra
Chief Operating Officer
ajay.malhotra@example.com | Gurugram

EXECUTIVE PROFILE
Operations leader with 22 years of experience scaling consumer businesses; P&L ownership of INR 4,000 Cr.

EXPERIENCE
Chief Operating Officer, Delhivery Ltd, Apr 2018 - Present
Vice President - Operations, Bharti Airtel Ltd, Jan 2010 - Mar 2018
Operations Manager, Hindustan Unilever Ltd, Jul 2004 - Dec 2009

EDUCATION
MBA, Indian School of Business, 2004
B.Tech Mechanical Engineering, IIT Delhi, 2002

SKILLS
P&L Management, Operations Management, Supply Chain, Strategic Planning, Leadership, Stakeholder Management, Change Management, Board Management
""",
"gt": {"skills": ["p&l management", "operations management", "supply chain", "strategic planning", "leadership", "stakeholder management", "change management", "board management"],
       "untracked_skills": [], "degrees": ["mba", "btech_mech"], "years": 22.3, "age": None, "category": "General",
       "jobs": [["Chief Operating Officer", "Delhivery Ltd"], ["Vice President - Operations", "Bharti Airtel Ltd"], ["Operations Manager", "Hindustan Unilever Ltd"]],
       "certifications": [],
       "relevant_roles": ["Chief Operating Officer (COO)", "Chief Executive Officer (CEO)", "Managing Director (MD)", "General Manager", "Operations Manager", "Vice President – Strategy", "Plant Manager"],
       "govt": {}},
},
{
"id": "r22", "format": "txt",
"text": """Divya Pillai
Product Manager
divya.pm@example.com

Experience
Senior Product Manager at Swiggy, Mar'22 - Present
Product Manager at MakeMyTrip, Jun'19 - Feb'22
Business Analyst at ZS Associates, Jul'17 - May'19

Education
MBA, IIM Bangalore, 2017
B.Tech Information Technology, Anna University, 2015

Skills
Product Management, Agile, Jira, SQL, Market Research, Stakeholder Management, Figma, Data Analysis
""",
"gt": {"skills": ["product management", "agile", "jira", "sql", "market research", "stakeholder management", "figma", "data analysis"],
       "untracked_skills": [], "degrees": ["mba", "btech_it"], "years": 9.3, "age": None, "category": "General",
       "jobs": [["Senior Product Manager", "Swiggy"], ["Product Manager", "MakeMyTrip"], ["Business Analyst", "ZS Associates"]],
       "certifications": [],
       "relevant_roles": ["Product Manager", "Project Manager", "Business Analyst", "Management Consultant", "Product Designer"],
       "govt": {}},
},
{
"id": "r23", "format": "docx",
"text": """Gaurav Agarwal
Sales Executive
gaurav.sales@example.com | 9414141414 | Jaipur

Experience
Area Sales Officer, Asian Paints Ltd, 2020 - 2024
Sales Executive, Dabur India Ltd, 2018 - 2019

Education
B.Com, University of Rajasthan, 2018

Skills
Sales, Negotiation, CRM, Customer Service, Market Research, Communication, Excel
""",
"gt": {"skills": ["sales", "negotiation", "crm", "customer service", "market research", "communication", "excel"],
       "untracked_skills": [], "degrees": ["bcom"], "years": 6.8, "age": None, "category": "General",
       "jobs": [["Area Sales Officer", "Asian Paints Ltd"], ["Sales Executive", "Dabur India Ltd"]],
       "certifications": [],
       "relevant_roles": ["Area Sales Manager", "Sales Executive", "Relationship Manager (Banking)", "Marketing Manager", "Brand Manager"],
       "govt": {}},
},
# ------------------------------------------------- healthcare & pharma
{
"id": "r24", "format": "txt",
"text": """Anjali Thomas
Staff Nurse
anjali.thomas@example.com | 9447766554 | Kottayam
Age: 26 | Category: General

Education
B.Sc Nursing, Kerala University of Health Sciences, 2022

Experience
Staff Nurse, Aster Medcity, Kochi, Aug 2022 - Present
- ICU patient care, emergency care and medication administration

Skills
Patient Care, Emergency Care, Pharmacology, Communication, Teamwork

Licenses & Certifications
Registered Nurse, Kerala Nursing Council
Basic Life Support (BLS) Certified - American Heart Association
""",
"gt": {"skills": ["patient care", "emergency care", "pharmacology", "communication", "teamwork"],
       "untracked_skills": [], "degrees": ["bsc_nursing"], "years": 4.3, "age": 26, "category": "General",
       "jobs": [["Staff Nurse", "Aster Medcity"]],
       "certifications": ["Registered Nurse, Kerala Nursing Council", "Basic Life Support (BLS) Certified - American Heart Association"],
       "relevant_roles": ["Staff Nurse", "Clinical Research Associate"],
       "govt": {"g39": True, "g7": True, "g5": False, "g40": False}},
},
{
"id": "r25", "format": "pdf",
"text": """Dr. Sameer Khan, MBBS
sameer.khan@example.com | 9811122233 | New Delhi
Age: 27, Category: OBC

EDUCATION
MBBS, Maulana Azad Medical College, 2023

EXPERIENCE
Junior Resident, Lok Nayak Hospital, Apr 2024 - Present
Intern, Maulana Azad Medical College, Mar 2023 - Feb 2024

SKILLS
Diagnosis, Patient Care, Emergency Care, Clinical Research, Pharmacology
""",
"gt": {"skills": ["diagnosis", "patient care", "emergency care", "clinical research", "pharmacology"],
       "untracked_skills": [], "degrees": ["mbbs"], "years": 3.6, "age": 27, "category": "OBC",
       "jobs": [["Junior Resident", "Lok Nayak Hospital"], ["Intern", "Maulana Azad Medical College"]],
       "certifications": [],
       "relevant_roles": ["Medical Officer / Resident Doctor", "Consultant Physician", "Clinical Research Associate"],
       "govt": {"g5": True, "g1": True, "g7": True, "g39": False, "g40": False}},
},
{
"id": "r26", "format": "txt",
"text": """Harini Venkat
Pharmacist
harini.v@example.com | 9884455667
Age 25 | Category: ST

Education
B.Pharm, The Tamil Nadu Dr. M.G.R. Medical University, 2023

Work
Pharmacist, Apollo Pharmacy, Jul 2023 - Present

Skills
Pharmacology, Patient Care, Customer Service, Inventory management
""",
"gt": {"skills": ["pharmacology", "patient care", "customer service"],
       "untracked_skills": ["inventory management"], "degrees": ["bpharm"], "years": 3.4, "age": 25, "category": "ST",
       "jobs": [["Pharmacist", "Apollo Pharmacy"]],
       "certifications": [],
       "relevant_roles": ["Pharmacist", "Medical Representative", "Clinical Research Associate"],
       "govt": {"g40": True, "g48": True, "g7": True, "g39": False}},
},
# ------------------------------------------------ law, education, media
{
"id": "r27", "format": "docx",
"text": """Advocate Ritu Saxena
ritu.saxena@example.com | 9810001112 | Delhi
Age: 29 | Category: General

Education
LL.B (3 year), Faculty of Law, University of Delhi, 2021
B.A. Political Science, Lady Shri Ram College, 2018

Experience
Associate, Khaitan & Co, Jan 2022 - Present
Legal research, drafting of commercial contracts, litigation support
Legal Intern, Supreme Court chambers, Jun 2020 - Aug 2020

Skills
Legal Research, Drafting, Contract Law, Litigation, Corporate Law, Compliance
""",
"gt": {"skills": ["legal research", "drafting", "contract law", "litigation", "corporate law", "compliance"],
       "untracked_skills": [], "degrees": ["llb", "ba"], "years": 5.1, "age": 29, "category": "General",
       "jobs": [["Associate", "Khaitan & Co"], ["Legal Intern", "Supreme Court chambers"]],
       "certifications": [],
       "relevant_roles": ["Legal Associate", "Corporate Counsel", "Company Secretary"],
       "govt": {"g41": True, "g1": True, "g7": True, "g13": False}},
},
{
"id": "r28", "format": "txt",
"text": """Sunita Devi
Teacher
sunita.devi@example.com | 9431122334 | Ranchi
Age: 31 | Category: ST

Education
M.A. English, Ranchi University, 2018
B.Ed, Ranchi University, 2019
B.A. English, Ranchi Women's College, 2016

Teaching Experience
TGT English, Delhi Public School Ranchi, 2019 - Present

Skills
Lesson Planning, Classroom Management, Curriculum Development, English, Hindi, Communication
""",
"gt": {"skills": ["lesson planning", "classroom management", "curriculum development", "english", "hindi", "communication"],
       "untracked_skills": [], "degrees": ["ma", "bed", "ba"], "years": 7.9, "age": 31, "category": "ST",
       "jobs": [["TGT English", "Delhi Public School Ranchi"]],
       "certifications": [],
       "relevant_roles": ["Teacher / Academic Counsellor", "Content Writer"],
       "govt": {"g35": True, "g36": True, "g38": True, "g33": True, "g13": True}},
},
{
"id": "r29", "format": "pdf",
"text": """Nikhil D'Souza
Content Writer & Editor
nikhil.writes@example.com

Experience
Senior Content Writer, Times Internet, Feb 2021 - Present
Copy Editor, Deccan Herald, 2018 - 2021

Education
BJMC, Manipal Institute of Communication, 2018

Skills
Content Writing, Editing, Journalism, SEO, Content Marketing, Video Editing, WordPress
""",
"gt": {"skills": ["content writing", "editing", "journalism", "seo", "content marketing", "video editing"],
       "untracked_skills": ["wordpress"], "degrees": ["bjmc"], "years": 8.9, "age": None, "category": "General",
       "jobs": [["Senior Content Writer", "Times Internet"], ["Copy Editor", "Deccan Herald"]],
       "certifications": [],
       "relevant_roles": ["Content Writer", "Digital Marketing Executive", "Brand Manager"],
       "govt": {}},
},
{
"id": "r30", "format": "docx",
"text": """Tanvi Shah
UI/UX Designer
tanvi.design@example.com | Ahmedabad

Experience
Product Designer, CRED, Jan 2023 - Present
UI/UX Designer, Simform Solutions, Jul 2020 - Dec 2022

Education
B.Des (Interaction Design), National Institute of Design, 2020

Skills
Figma, Adobe XD, Wireframing, UX Research, UI Design, Photoshop, Illustrator, Prototyping

Certifications
Google UX Design Professional Certificate
""",
"gt": {"skills": ["figma", "adobe xd", "wireframing", "ux research", "ui design", "photoshop", "illustrator"],
       "untracked_skills": ["prototyping"], "degrees": ["bdes"], "years": 6.3, "age": None, "category": "General",
       "jobs": [["Product Designer", "CRED"], ["UI/UX Designer", "Simform Solutions"]],
       "certifications": ["Google UX Design Professional Certificate"],
       "relevant_roles": ["UI/UX Designer", "Product Designer", "Graphic Designer"],
       "govt": {}},
},
# ------------------------------------------------- govt aspirants & misc
{
"id": "r31", "format": "txt",
"text": """Amit Kumar Yadav
amit.yadav@example.com | 9798765432 | Varanasi
DOB: 10/01/2000
Category: OBC

Education
B.A. (History, Political Science), Banaras Hindu University, 2021
Intermediate (Arts), UP Board, 2018
High School (Class 10), UP Board, 2016

Preparing for UPSC Civil Services and SSC CGL.

Skills
General Awareness, Current Affairs, Reasoning, Quantitative Aptitude, English, Hindi
""",
"gt": {"skills": ["general awareness", "current affairs", "reasoning", "quantitative aptitude", "english", "hindi"],
       "untracked_skills": [], "degrees": ["ba", "12th_arts", "10th"], "years": 0.0, "age": 26, "category": "OBC",
       "jobs": [],
       "certifications": [],
       "relevant_roles": ["Management Trainee", "Customer Support Associate", "Content Writer", "Teacher / Academic Counsellor"],
       "govt": {"g1": True, "g7": True, "g12": True, "g21": True, "g3": False, "g14": False}},
},
{
"id": "r32", "format": "pdf",
"text": """Sandeep Rawat
sandeep.rawat@example.com | 9412000000 | Dehradun
Age: 19 | Category: General

Education
Class 12 (PCM), CBSE, 2025, 88%
Class 10, CBSE, 2023

Activities
NCC 'B' Certificate; state-level athletics

Skills
Physical Fitness, Mathematics, English, Leadership
""",
"gt": {"skills": ["physical fitness", "english", "leadership"],
       "untracked_skills": ["mathematics"], "degrees": ["12th_sci", "10th"], "years": 0.0, "age": 19, "category": "General",
       "jobs": [],
       "certifications": ["NCC 'B' Certificate"],
       "relevant_roles": ["Customer Support Associate", "Hotel Operations Trainee"],
       "govt": {"g29": True, "g8": True, "g22": True, "g7": False, "g11": True}},
},
{
"id": "r33", "format": "txt",
"text": """Priyanka Das
Agri Business Graduate
priyanka.das@example.com | 9437000111 | Bhubaneswar
Age: 24 | Category: SC

Education
B.Sc (Hons) Agriculture, OUAT Bhubaneswar, 2024

Internship
Rural Agricultural Work Experience (RAWE), OUAT, Jan 2024 - Apr 2024

Skills
Agronomy, Research, Market Research, Data Analysis, Excel, Odia, Hindi, English
""",
"gt": {"skills": ["agronomy", "research", "market research", "data analysis", "excel", "hindi", "english"],
       "untracked_skills": ["odia"], "degrees": ["bsc_agri"], "years": 0.25, "age": 24, "category": "SC",
       "jobs": [["Rural Agricultural Work Experience (RAWE)", "OUAT"]],
       "certifications": [],
       "relevant_roles": ["Agri Business Officer", "Supply Chain Analyst", "Business Analyst"],
       "govt": {"g46": True, "g6": True, "g18": True, "g7": True, "g39": False}},
},
{
"id": "r34", "format": "docx",
"text": """Rakesh Menon
Cybersecurity Analyst
rakesh.sec@example.com | 9995551234

EXPERIENCE
Security Analyst – SOC, Wipro Ltd, Nov 2022 – Present
SIEM monitoring (Splunk), incident response, vulnerability assessment with Nessus
Network Engineer, Tata Communications, Jun 2020 – Oct 2022

EDUCATION
B.Tech Computer Science & Engineering, Amrita Vishwa Vidyapeetham, 2020

SKILLS
SIEM, Splunk, Network Security, Vulnerability Assessment, Ethical Hacking, Networking, Linux, Python

CERTIFICATIONS
CompTIA Security+
Certified Ethical Hacker (CEH)
""",
"gt": {"skills": ["siem", "network security", "vulnerability assessment", "ethical hacking", "networking", "linux", "python"],
       "untracked_skills": ["splunk", "incident response", "nessus"], "degrees": ["btech_cse"], "years": 6.4, "age": None, "category": "General",
       "jobs": [["Security Analyst – SOC", "Wipro Ltd"], ["Network Engineer", "Tata Communications"]],
       "certifications": ["CompTIA Security+", "Certified Ethical Hacker (CEH)"],
       "relevant_roles": ["Cybersecurity Analyst", "DevOps Engineer", "Cloud Engineer"],
       "govt": {}},
},
{
"id": "r35", "format": "pdf",
"text": """Joseph Mathew
Hotel Management Graduate
joseph.m@example.com | 9446000777

Education
BHM (Bachelor of Hotel Management), IHM Kovalam, 2024

Experience
Front Office Trainee, Taj Malabar Resort & Spa, Jul 2024 – Jun 2025
Industrial Trainee, The Leela Palace, Dec 2023 – Mar 2024

Skills
Hospitality, Customer Service, Communication, English, Teamwork, Opera PMS
""",
"gt": {"skills": ["hospitality", "customer service", "communication", "english", "teamwork"],
       "untracked_skills": ["opera pms"], "degrees": ["bhm"], "years": 1.2, "age": None, "category": "General",
       "jobs": [["Front Office Trainee", "Taj Malabar Resort & Spa"], ["Industrial Trainee", "The Leela Palace"]],
       "certifications": [],
       "relevant_roles": ["Hotel Operations Trainee", "Customer Support Associate", "Sales Executive"],
       "govt": {}},
},
{
"id": "r36", "format": "txt",
"text": """VARUN GUPTA
CTO & Co-founder | Engineering Leader
varun@example.com | Bengaluru

SUMMARY
Engineering leader with 19 years of experience building SaaS platforms; scaled teams from 5 to 200 engineers.

CAREER HISTORY
Co-founder & CTO — Leadsquared Technologies — 2015 - Present
Director of Engineering — Flipkart Internet Pvt Ltd — 2011 - 2014
Senior Software Engineer — Yahoo India — 2007 - 2010

EDUCATION
M.Tech Computer Science, IIT Bombay, 2007
B.Tech Computer Science, NIT Warangal, 2005

SKILLS
System Design, Leadership, Team Management, Strategic Planning, AWS, Java, Fundraising, Business Strategy
""",
"gt": {"skills": ["system design", "leadership", "team management", "strategic planning", "aws", "java", "fundraising", "business strategy"],
       "untracked_skills": ["saas"], "degrees": ["mtech", "btech_cse"], "years": 19.0, "age": None, "category": "General",
       "jobs": [["Co-founder & CTO", "Leadsquared Technologies"], ["Director of Engineering", "Flipkart Internet Pvt Ltd"], ["Senior Software Engineer", "Yahoo India"]],
       "certifications": [],
       "relevant_roles": ["Chief Technology Officer (CTO)", "Director of Engineering", "Engineering Manager", "Head of AI / Analytics", "Chief Executive Officer (CEO)", "Solutions / Cloud Architect"],
       "govt": {}},
},
]
