"""Curated skill suggestions grouped by career domain."""

SKILL_CATALOG: dict[str, tuple[str, ...]] = {
    "Programming Languages": (
        "Python", "JavaScript", "TypeScript", "Java", "C", "C++", "C#", "Go", "Rust", "Ruby",
        "PHP", "Kotlin", "Swift", "R", "Scala", "Bash", "PowerShell", "Dart",
    ),
    "Artificial Intelligence and Machine Learning": (
        "Machine Learning", "scikit-learn", "PyTorch", "TensorFlow", "Keras", "XGBoost",
        "Computer Vision", "Natural Language Processing", "Reinforcement Learning", "Model Evaluation",
        "Feature Engineering", "ONNX",
    ),
    "Generative AI and LLMs": (
        "Prompt Engineering", "Retrieval-Augmented Generation", "LLM Evaluation", "Fine-Tuning",
        "Hugging Face Transformers", "OpenAI API", "Vector Search", "FAISS", "Structured Outputs",
        "LLM Observability",
    ),
    "Data Science": (
        "Pandas", "NumPy", "SciPy", "Statistical Modeling", "A/B Testing", "Time Series Forecasting",
        "Jupyter", "Matplotlib", "Seaborn", "Experimental Design",
    ),
    "Data Analytics and Business Intelligence": (
        "SQL", "Microsoft Excel", "Power BI", "Tableau", "Looker", "DAX", "Power Query",
        "Dashboard Design", "Data Visualization", "KPI Reporting",
    ),
    "Data Engineering": (
        "Apache Spark", "Apache Kafka", "Apache Airflow", "Apache Flink", "dbt", "ETL",
        "Data Warehousing", "Data Quality", "Data Modeling", "Stream Processing",
    ),
    "Databases": (
        "PostgreSQL", "MySQL", "SQLite", "Microsoft SQL Server", "Oracle Database", "MongoDB",
        "Redis", "Snowflake", "BigQuery", "DynamoDB",
    ),
    "Frontend Development": (
        "HTML", "CSS", "React", "Next.js", "Vue.js", "Angular", "Svelte", "Tailwind CSS",
        "Web Accessibility", "Responsive Design",
    ),
    "Backend Development": (
        "Node.js", ".NET", "Django", "FastAPI", "Flask", "Spring Boot", "Express.js", "GraphQL",
        "REST APIs", "gRPC",
    ),
    "Mobile Development": (
        "Flutter", "React Native", "SwiftUI", "Jetpack Compose", "Android SDK", "iOS Development",
        "Mobile Performance", "Firebase",
    ),
    "Cloud Computing": (
        "AWS", "Microsoft Azure", "Google Cloud", "Cloud Architecture", "AWS Lambda",
        "Amazon S3", "Azure Functions", "Cloud Cost Management",
    ),
    "DevOps": (
        "Docker", "Kubernetes", "Terraform", "Ansible", "GitHub Actions", "Jenkins", "CI/CD",
        "Prometheus", "Grafana", "MLflow",
    ),
    "Cybersecurity": (
        "Threat Modeling", "Security Monitoring", "Incident Response", "Identity and Access Management",
        "Security Auditing", "Vulnerability Management", "SIEM", "Digital Forensics",
    ),
    "Software Engineering": (
        "Git", "System Design", "Code Review", "Software Architecture", "Object-Oriented Design",
        "Design Patterns", "Refactoring", "Technical Documentation",
    ),
    "Software Testing": (
        "Pytest", "Playwright", "Selenium", "JUnit", "Postman", "Unit Testing", "Integration Testing",
        "Load Testing", "Test Planning",
    ),
    "Networking": (
        "TCP/IP", "DNS", "HTTP", "Routing", "Switching", "Wireshark", "Network Troubleshooting",
        "Load Balancing",
    ),
    "UI/UX Design": (
        "Figma", "Wireframing", "Prototyping", "User Research", "Usability Testing", "Interaction Design",
        "Information Architecture", "Design Systems",
    ),
    "Business and Product Management": (
        "Business Analysis", "Requirements Gathering", "Product Strategy", "Product Roadmapping",
        "User Stories", "Market Research", "Stakeholder Management", "Process Mapping",
    ),
    "Project Management": (
        "Scrum", "Kanban", "Project Planning", "Risk Management", "Resource Planning",
        "Budget Management", "Jira", "Agile Delivery",
    ),
    "Finance and Accounting": (
        "Financial Modeling", "Financial Reporting", "Bookkeeping", "Accounts Payable", "Accounts Receivable",
        "Cost Accounting", "Financial Analysis", "Variance Analysis",
    ),
    "Marketing": (
        "Search Engine Optimization", "Content Marketing", "Google Analytics", "Email Marketing",
        "Social Media Marketing", "Paid Search", "Copywriting", "Conversion Optimization",
    ),
    "Human Resources": (
        "Talent Acquisition", "Onboarding", "Performance Management", "Workforce Planning",
        "Employee Relations", "Compensation Analysis", "HR Analytics", "Learning and Development",
    ),
    "Interpersonal Skills": (
        "Communication", "Active Listening", "Teamwork", "Empathy", "Negotiation",
        "Conflict Resolution", "Adaptability", "Coaching", "Facilitation", "Public Speaking",
    ),
}

ROLE_SKILLS: dict[str, tuple[str, ...]] = {
    "Data Analyst": ("SQL", "Microsoft Excel", "Power BI", "Data Visualization"),
    "Data Scientist": ("Python", "Statistical Modeling", "Pandas", "Model Evaluation"),
    "AI/ML Engineer": ("Python", "PyTorch", "Feature Engineering", "Model Evaluation"),
    "Data Engineer": ("SQL", "Apache Spark", "ETL", "Data Modeling"),
    "Software Engineer": ("Git", "System Design", "Code Review", "Unit Testing"),
    "Frontend Developer": ("JavaScript", "React", "CSS", "Web Accessibility"),
    "Backend Developer": ("REST APIs", "PostgreSQL", "Node.js", "Integration Testing"),
    "Full Stack Developer": ("React", "REST APIs", "PostgreSQL", "Git"),
    "Cloud Engineer": ("AWS", "Terraform", "Cloud Architecture", "Cloud Cost Management"),
    "DevOps Engineer": ("CI/CD", "Docker", "Kubernetes", "Prometheus"),
    "Cybersecurity Analyst": ("SIEM", "Threat Modeling", "Incident Response", "Security Monitoring"),
    "Business Analyst": ("Business Analysis", "Requirements Gathering", "Process Mapping", "Active Listening"),
    "Product Manager": ("Product Strategy", "Product Roadmapping", "User Stories", "Stakeholder Management"),
    "HR Professional": ("Talent Acquisition", "Onboarding", "Employee Relations", "Empathy"),
    "Digital Marketing Specialist": (
        "Search Engine Optimization", "Google Analytics", "Content Marketing", "Paid Search",
    ),
}
