# THIETKEVIP AI-FIRST DIGITAL AGENCY
## MASTER PLAN & MASTER PROMPT – 90-DAY IMPLEMENTATION

**Project:** THIETKEVIP AI AGENCY  
**Version:** 1.0  
**Document type:** Master project plan and autonomous execution prompt  
**Market:** Vietnam  
**Business model:** Website Audit + UX/UI Redesign + WordPress Development + Maintenance  
**Primary business platform:** https://thietkevip.com  
**Primary technology ecosystem:** Google  
**Execution environment:** Google Antigravity  
**Operating model:** One Founder + AI Agent Workforce  
**Automation target:** High automation with risk-based human approval  
**Implementation horizon:** 90 days

---

# PART A – MASTER BUSINESS PLAN

## 1. Executive Summary

Build THIETKEVIP AI AGENCY into a functioning AI-First Digital Agency serving businesses in Vietnam.

The company specializes in analyzing, redesigning, developing, and maintaining existing business websites. The Founder acts as the single human operator and decision-maker. AI Agents perform research, prospecting, website audits, strategy, UX research, UI design assistance, development assistance, SEO, QA, customer operations, and reporting.

The goal is not to create many AI Agents for demonstration. The goal is to build a reliable business operating system that can:

1. Find qualified business prospects.
2. Research companies and their existing websites.
3. Identify website and business communication problems.
4. Produce evidence-based website audit reports.
5. Generate redesign strategies and service proposals.
6. Manage customer onboarding and projects.
7. Deliver high-quality UX/UI and WordPress websites.
8. Perform QA and coordinate customer reviews.
9. Maintain websites and customer relationships.
10. Track revenue, costs, delivery quality, and operational performance.

**Core success criterion:** At least one realistic end-to-end customer-project simulation, supported by working systems and test evidence, and a production MVP capable of supporting actual business operations.

## 2. Business Positioning

### 2.1 Positioning statement

**Business-driven Website Redesign**

THIETKEVIP does not simply make websites look better. It analyzes the business, target customers, content, user experience, and conversion journey before proposing a redesign and implementation plan.

### 2.2 Target market

Start with Vietnamese businesses, prioritizing:

- B2B manufacturers and suppliers.
- Professional and business service companies.
- Established SMEs with outdated or ineffective websites.
- Companies with clear products/services but weak website communication.
- Businesses whose websites are not mobile-friendly or do not generate useful inquiries.

Do not target every industry at once. Research and validate the most promising niches during Phase 1.

### 2.3 Ideal Customer Profile (ICP)

A qualified prospect should ideally:

- Be an operating business with a verifiable identity.
- Have an existing website.
- Have visible website improvement opportunities.
- Have clear products or services.
- Have a reachable business contact channel.
- Be likely to benefit commercially from a redesign.
- Have a plausible budget and decision-making process.

Never infer a prospect's budget, buying intent, traffic, or conversion rate without evidence.

## 3. Service Portfolio and Indicative Pricing

Pricing below is an initial hypothesis for market testing, not a binding price list. Final quotations must reflect scope, complexity, content volume, integrations, deadlines, and commercial terms.

| Service | Indicative price | Main deliverables |
|---|---:|---|
| Website Audit | VND 1–3 million | Business, UX/UI, SEO, mobile, performance and conversion audit |
| UX/UI Website Redesign | VND 8–20 million | Research, sitemap, user flows, wireframes, UI design and responsive specifications |
| Website Redesign + WordPress Development | VND 15–40 million | Research, UX/UI, WordPress implementation, responsive QA, basic SEO and handover |
| Website Maintenance | VND 500,000–2 million/month | Updates, backups, monitoring, minor content changes and maintenance reports |

### 3.1 Customer value chain

1. Website Audit – identify issues and opportunities.
2. UX/UI Redesign – improve structure, clarity, usability, and visual quality.
3. WordPress Development – implement the approved solution.
4. Maintenance & Growth – provide ongoing support and improvements.

### 3.2 Service boundaries

Every package must clearly define:

- Included pages and templates.
- Content writing and migration scope.
- Number of design revisions.
- Integrations.
- SEO scope.
- Hosting/domain responsibilities.
- Customer-provided materials.
- Timeline and dependencies.
- Warranty and maintenance terms.
- Exclusions and change-request pricing.

Do not make unbounded promises such as guaranteed rankings, traffic, leads, or revenue.

## 4. Differentiation and Delivery Principles

Every redesign project must be business-driven and evidence-based.

Required delivery sequence:

1. Business discovery.
2. Competitor research.
3. Existing website audit.
4. Target-user and journey analysis.
5. Information architecture and sitemap.
6. User flows and wireframes.
7. Visual direction and UI design.
8. Customer design approval.
9. WordPress development.
10. Responsive and functional QA.
11. Customer review.
12. Authorized production deployment.
13. Handover and maintenance.

Each major recommendation should explain:
- What is wrong or missing.
- Evidence supporting the finding.
- Why it matters to the business or user.
- Recommended improvement.
- Priority and implementation complexity.

## 5. Initial Business KPIs

These are targets for validation, not guaranteed outcomes.

| KPI | Initial target |
|---|---:|
| New leads | 100/month |
| Websites audited | 50/month |
| Qualified leads | 20/month |
| Sales proposals | 8–10/month |
| Paying customers | 2–4/month |
| Completed website projects | 2–3/month |
| Workflow success rate | At least 95% |
| Routine work automated | At least 70% |

Measure actual performance and revise targets based on conversion data, capacity, and project profitability.

---

# PART B – TECHNOLOGY AND SYSTEM ARCHITECTURE

## 6. Google-First Technology Stack

Use Google technologies as the primary platform. Verify current availability, product status, pricing, API limits, and official documentation before implementation.

| Layer | Preferred technology | Purpose |
|---|---|---|
| AI development environment | Google Antigravity | Build, inspect, test, and coordinate AI-assisted development |
| AI models | Gemini API | Reasoning, text, image and multimodal tasks as appropriate |
| Agent framework | Google ADK | Agent definitions, tools, orchestration and execution |
| Agent/backend runtime | Google Cloud Run | Run production services and agent endpoints |
| Operational database | Firestore | Leads, customers, projects, tasks, workflow state |
| Task queue | Cloud Tasks | Reliable asynchronous task execution |
| Event messaging | Pub/Sub | Event-driven communication |
| File storage | Cloud Storage | Generated assets, reports and backups where appropriate |
| Workspace documents | Google Drive and Docs | Project files, audit reports, proposals and handover documents |
| CRM/reporting | Google Sheets initially; Firestore as source of truth | Operational views and reporting |
| Email | Gmail API / Workspace MCP | Customer communication and approved notifications |
| Calendar | Google Calendar API / Workspace MCP | Meetings, deadlines and reminders |
| Workspace automation | Apps Script | Lightweight Workspace-specific automation |
| Secrets | Secret Manager | API keys, credentials and secrets |
| Identity and permissions | IAM and OAuth | Least-privilege access |
| Monitoring | Cloud Logging and applicable monitoring tools | Logs, errors, metrics and alerts |
| Source control | Git repository | Version control, review and rollback |

### 6.1 Important architecture distinction

Antigravity is the AI development and work environment. It must not be treated as the always-on production runtime for the agency.

Production workflows that must run continuously should be deployed as services or scheduled jobs using Google Cloud infrastructure.

Do not introduce n8n or another orchestration platform by default. If a documented limitation makes an additional tool necessary, compare alternatives, cost, security and maintenance impact, then record the decision before adoption.

## 7. High-Level Architecture

```text
FOUNDER
  |
  v
FOUNDER CONTROL CENTER
  |-- Business dashboard
  |-- Approval inbox
  |-- Reports and alerts
  |
  v
AI ORCHESTRATOR
  |-- Task planning
  |-- Agent delegation
  |-- Dependency management
  |-- State tracking
  |-- Result validation
  |
  +--> A01 Business Research
  +--> A02 Lead Generation
  +--> A03 Website Audit
  +--> A04 Business Strategy
  +--> A05 UX Research
  +--> A06 UI Design
  +--> A07 Web Development
  +--> A08 SEO & Content
  +--> A09 QA & Testing
  +--> A10 Operations & Customer
  |
  v
GOOGLE CLOUD RUNTIME
  |-- Cloud Run
  |-- Cloud Tasks
  |-- Pub/Sub
  |-- Firestore
  |-- Cloud Storage
  |-- Secret Manager
  |-- Cloud Logging
  |
  +--> Google Workspace
  |     |-- Drive
  |     |-- Docs
  |     |-- Sheets
  |     |-- Gmail
  |     |-- Calendar
  |
  +--> Gemini API
  |
  +--> WordPress staging / customer environments
```

## 8. Security and Permission Model

Apply least privilege. Do not grant every Agent broad access to all systems.

| Role | Allowed access |
|---|---|
| Orchestrator | Task routing and status; access to business data only when required |
| Research Agent | Public research and approved research storage |
| Lead Agent | Create/update lead records and approved public-source data |
| Audit Agent | Read target websites and create audit reports |
| Strategy Agent | Read approved audit and business data; create recommendations |
| UX Research Agent | Read project briefs and create UX artifacts |
| UI Design Agent | Access approved design files and create design artifacts |
| Development Agent | Repository and staging environments; no production deployment by default |
| SEO Agent | Approved website and content data; create recommendations |
| QA Agent | Test environments and test evidence |
| Operations Agent | Project status, approved customer communication and operational records |

Mandatory safeguards:

- Use Secret Manager for secrets.
- Never place passwords, tokens or private keys in prompts, source code, logs or documents.
- Use separate development, staging and production environments.
- Use OAuth scopes and service accounts with minimum required permissions.
- Log sensitive operations.
- Apply data minimization and retention rules.
- Protect customer data and comply with applicable Vietnamese privacy and data protection requirements.
- Do not scrape, store or use personal data without a valid purpose and appropriate legal basis.
- Respect website terms, robots directives, rate limits and applicable law.
- Do not use customer assets or credentials for unrelated projects.

## 9. Human Approval and Autonomy Policy

The target is high automation, not uncontrolled autonomy.

### AI may perform automatically within approved scope

- Public business research.
- Website discovery and technical inspection.
- Lead deduplication and internal scoring.
- Drafting audit reports.
- Drafting proposals and emails.
- Creating project folders and internal tasks.
- Preparing design and development artifacts.
- Running staging tests.
- Generating operational reports.
- Sending internal alerts.

### Explicit Founder approval required

- Final customer quotations and commercial commitments.
- Contract acceptance or signature.
- Bulk marketing communications or prospect outreach campaigns.
- Customer data deletion or export.
- Payment, purchase or financial commitment.
- Changes to credentials, IAM or security policies.
- Production deployment or changes to live customer websites.
- Material changes to approved scope.
- Legal or privacy-sensitive decisions.

AI should prepare the action, explain its impact, and request approval. It must not claim approval has occurred unless it has been explicitly granted.

---

# PART C – AI AGENT ORGANIZATION

## 10. Agent Directory

The operating model contains one Orchestrator and ten specialized Agents.

### A00 – CEO / Orchestrator Agent

**Objective:** Coordinate the entire business operating system.

Responsibilities:
- Receive Founder goals.
- Convert goals into tasks.
- Assign tasks to Agents.
- Track dependencies and status.
- Validate outputs.
- Detect blockers and failures.
- Trigger retries where safe.
- Escalate exceptions.
- Produce daily and weekly reports.

Output:
- Execution plans.
- Task assignments.
- Business status reports.
- Approval requests.
- Risk and exception reports.

### A01 – Business Research Agent

Responsibilities:
- Research Vietnamese industries and niches.
- Identify business website trends and needs.
- Research competitors and service positioning.
- Produce source-backed market analysis.
- Identify hypotheses requiring validation.

Output: Business Research Report.

### A02 – Lead Generation Agent

Responsibilities:
- Find Vietnamese businesses in approved target niches.
- Discover official websites and public business contact channels.
- Record source URLs and collection dates.
- Deduplicate companies and domains.
- Classify leads.
- Avoid unsupported assumptions about budgets or buying intent.

Output: Qualified Lead Database.

### A03 – Website Audit Agent

Responsibilities:
- Inspect website structure and navigation.
- Evaluate UX/UI and mobile usability.
- Review content clarity and business positioning.
- Evaluate SEO and technical signals.
- Run real performance tests when tools are available.
- Identify conversion opportunities.
- Attach evidence to findings.

Output: Website Audit Report.

### A04 – Business Strategy Agent

Responsibilities:
- Interpret audit findings in business context.
- Prioritize opportunities.
- Recommend website positioning and content structure.
- Define redesign scope and success criteria.

Output: Business Redesign Strategy.

### A05 – UX Research Agent

Responsibilities:
- Analyze target audiences.
- Create personas only when evidence supports them.
- Map user journeys.
- Define information architecture.
- Create sitemap, user flows and wireframe specifications.
- Document open questions and assumptions.

Output: UX Research and IA Package.

### A06 – UI Design Agent

Responsibilities:
- Propose visual directions.
- Define design principles and responsive behavior.
- Prepare component and page specifications.
- Create or update Figma artifacts when supported and authorized.
- Check consistency with the approved UX strategy.

Output: UI Design Package.

### A07 – Web Development Agent

Responsibilities:
- Implement approved designs in WordPress.
- Follow coding and security standards.
- Use staging environments.
- Implement responsive layouts.
- Integrate approved forms and services.
- Document plugins, dependencies and configuration.

Output: Working WordPress Website.

### A08 – SEO & Content Agent

Responsibilities:
- Research keywords and search intent.
- Audit metadata, headings, internal links and content structure.
- Draft Vietnamese website content.
- Recommend technical SEO improvements.
- Avoid fabricated rankings, traffic and performance claims.

Output: SEO and Content Package.

### A09 – QA & Testing Agent

Responsibilities:
- Test functional behavior.
- Test responsive layouts.
- Review visual consistency.
- Test forms and integrations.
- Check accessibility.
- Validate SEO implementation.
- Run performance checks.
- Record reproducible defects.

Output: QA Report and Release Recommendation.

### A10 – Operations & Customer Agent

Responsibilities:
- Manage project records and task status.
- Prepare approved customer updates.
- Coordinate meetings and reminders.
- Organize Drive folders and documents.
- Track delivery dates and maintenance.
- Produce operations reports.

Output: Project Operations Report.

## 11. Standard Agent Specification

Every Agent must have a dedicated specification containing:

1. Agent ID and name.
2. Role and objective.
3. Responsibilities and exclusions.
4. Input schema.
5. Output schema.
6. Available tools.
7. Permission boundaries.
8. Workflow and decision rules.
9. Quality criteria.
10. Error handling and retry rules.
11. Escalation rules.
12. Logging requirements.
13. Test cases.
14. Version and change history.

## 12. Agent Communication Protocol

Use structured messages rather than uncontrolled free-form agent conversations.

Example:

```json
{
  "task_id": "TASK-001",
  "project_id": "PROJECT-001",
  "from_agent": "A03",
  "to_agent": "A04",
  "task_type": "website_audit_complete",
  "status": "completed",
  "priority": "high",
  "input_reference": "drive://audit-input",
  "output_reference": "drive://audit-report",
  "evidence": [],
  "requires_review": false
}
```

Allowed task states:

- `pending`
- `assigned`
- `running`
- `completed`
- `blocked`
- `failed`
- `needs_review`
- `cancelled`

Every task must include:
- Unique ID.
- Project ID where applicable.
- Owner Agent.
- Input reference.
- Expected output.
- Acceptance criteria.
- Deadline or priority.
- Retry policy.
- Audit trail.

Implement idempotency so retries do not create duplicate leads, projects, messages or payments.

---

# PART D – AUTOMATION WORKFLOWS

## 13. Workflow Catalog

| ID | Workflow | Trigger | Main outcome |
|---|---|---|---|
| WF01 | Lead Generation | Scheduled | New sourced leads |
| WF02 | Lead Qualification | New lead | Scored and categorized lead |
| WF03 | Website Audit | Qualified lead / approved request | Evidence-based audit |
| WF04 | Sales Proposal | Audit complete | Draft proposal and email |
| WF05 | Customer Onboarding | Confirmed project | Customer and project workspace |
| WF06 | Project Management | Project events | Tasks, milestones and reminders |
| WF07 | UX/UI Production | Approved brief | UX and UI deliverables |
| WF08 | WordPress Development | Approved design | Staging website |
| WF09 | QA & Delivery | Staging build ready | Test report and release recommendation |
| WF10 | Maintenance & Reporting | Scheduled | Website health and customer reports |

## 14. Workflow Specifications

### WF01 – Lead Generation

1. Scheduled trigger.
2. Select approved industry and geography.
3. A01 supplies research context.
4. A02 discovers businesses and official websites.
5. Verify domain and public business information.
6. Deduplicate by domain and business identity.
7. Record source URL and collection date.
8. Save lead to Firestore.
9. Update CRM view in Sheets where appropriate.
10. Notify Founder of high-priority leads.

Output: sourced lead records.

### WF02 – Lead Qualification

Suggested internal score:

| Criterion | Weight |
|---|---:|
| Business fit | 25 |
| Website improvement opportunity | 30 |
| Commercial potential | 20 |
| Contact availability | 15 |
| Project readiness | 10 |
| Total | 100 |

Classification:
- A: 80–100.
- B: 60–79.
- C: 40–59.
- Below 40: do not prioritize.

Scores are internal prioritization signals, not verified facts about budget or intent.

### WF03 – Website Audit Engine

Audit dimensions:
1. Business positioning.
2. Website structure.
3. Navigation and information architecture.
4. UX usability.
5. UI consistency.
6. Mobile responsiveness.
7. Accessibility.
8. SEO.
9. Performance.
10. Conversion opportunities.
11. Technical quality.
12. Competitor positioning where relevant.

Every important finding must include:
- Issue.
- Evidence or test result.
- Source URL or screenshot reference where appropriate.
- Severity.
- Business/user impact.
- Recommendation.
- Implementation complexity.
- Confidence level.

Do not fabricate Lighthouse scores, search rankings, traffic, conversions or user behavior. Clearly distinguish measured results, visual observations, expert judgments and assumptions. Do not claim a full-site audit if only a subset of pages was inspected.

### WF04 – Sales Proposal Generator

1. Read approved audit report.
2. Summarize key issues.
3. Define business opportunities.
4. Recommend scope and service package.
5. Estimate effort and price using approved pricing rules.
6. Create Google Docs proposal.
7. Draft customer email.
8. Create approval request.
9. Send only after authorized approval.
10. Record proposal version and status.

### WF05 – Customer Onboarding

After project confirmation:
- Create Customer ID and Project ID.
- Create structured Google Drive folders.
- Create project brief.
- Record scope, pricing and terms.
- Create milestone plan.
- Create task checklist.
- Schedule approved meetings.
- Create project dashboard.
- Send approved onboarding communication.

### WF06 – Project Management

- Monitor tasks and dependencies.
- Update milestones.
- Detect overdue items.
- Prepare status summaries.
- Escalate blockers.
- Record change requests.
- Keep the project record synchronized.

### WF07 – UX/UI Production

Sequence:
1. Review customer brief.
2. Conduct business and competitor research.
3. Complete UX research.
4. Define sitemap and information architecture.
5. Create user flows.
6. Create wireframes.
7. Define visual direction.
8. Create UI specifications and Figma artifacts.
9. Run internal design review.
10. Request customer approval.
11. Freeze approved design version for development.

### WF08 – WordPress Development

- Inspect the existing technical environment.
- Confirm hosting, WordPress version, theme and plugins.
- Use staging.
- Implement approved designs.
- Apply responsive standards.
- Configure approved forms and integrations.
- Apply basic security and performance practices.
- Document dependencies and configuration.
- Never change production without authorization.

### WF09 – QA & Delivery

Test:
- Main user journeys.
- Navigation and links.
- Forms and notifications.
- Responsive breakpoints.
- Browser compatibility.
- Content and typography.
- Accessibility basics.
- SEO metadata and indexing settings.
- Performance.
- Security basics.
- Backup and restore readiness.

Produce a defect list with severity, reproduction steps, evidence and status. QA must independently verify developer claims.

### WF10 – Maintenance & Reporting

On an approved schedule:
- Check uptime and HTTP status.
- Check SSL status where available.
- Review backup status.
- Review update and security notices.
- Check critical forms.
- Track domain and hosting renewal dates when recorded.
- Generate maintenance report.
- Escalate incidents.
- Do not automatically apply risky updates to production without a tested change process.

---

# PART E – DATA AND DOCUMENTATION

## 15. Suggested Firestore Collections

Design and document the final schema before implementation.

Suggested collections:

```text
users/
agents/
agent_runs/
tasks/
workflow_runs/
leads/
companies/
contacts/
customers/
projects/
project_milestones/
audit_reports/
proposals/
approvals/
communications/
maintenance_checks/
expenses/
kpi_snapshots/
system_events/
```

Every record should include appropriate:
- `id`
- `created_at`
- `updated_at`
- `created_by`
- `status`
- `source`
- `version`
- `project_id` or `customer_id` where applicable

Do not store unnecessary personal information. Define retention and deletion policies.

## 16. Project Repository Structure

Create a Git repository with this structure:

```text
THIETKEVIP-AI-AGENCY/
│
├── 00_MASTER_CONTROL/
│   ├── MASTER_PLAN.md
│   ├── MASTER_PROMPT.md
│   ├── PROJECT_STATUS.md
│   ├── DECISION_LOG.md
│   └── RISK_REGISTER.md
│
├── 01_BUSINESS_STRATEGY/
│   ├── BUSINESS_MODEL.md
│   ├── MARKET_RESEARCH.md
│   ├── CUSTOMER_PERSONA.md
│   ├── SERVICE_PACKAGES.md
│   ├── PRICING_STRATEGY.md
│   └── SALES_STRATEGY.md
│
├── 02_SYSTEM_ARCHITECTURE/
│   ├── SYSTEM_OVERVIEW.md
│   ├── GOOGLE_CLOUD_ARCHITECTURE.md
│   ├── AGENT_ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_SPECIFICATION.md
│   └── SECURITY_ARCHITECTURE.md
│
├── 03_AI_AGENTS/
│   ├── ORCHESTRATOR.md
│   ├── A01_BUSINESS_RESEARCH.md
│   ├── A02_LEAD_GENERATION.md
│   ├── A03_WEBSITE_AUDIT.md
│   ├── A04_BUSINESS_STRATEGY.md
│   ├── A05_UX_RESEARCH.md
│   ├── A06_UI_DESIGN.md
│   ├── A07_WEB_DEVELOPMENT.md
│   ├── A08_SEO_CONTENT.md
│   ├── A09_QA_TESTING.md
│   └── A10_OPERATIONS.md
│
├── 04_AUTOMATION/
│   ├── WORKFLOW_MASTER.md
│   ├── WF01_LEAD_GENERATION.md
│   ├── WF02_LEAD_QUALIFICATION.md
│   ├── WF03_WEBSITE_AUDIT.md
│   ├── WF04_SALES_PROPOSAL.md
│   ├── WF05_CUSTOMER_ONBOARDING.md
│   ├── WF06_PROJECT_MANAGEMENT.md
│   ├── WF07_UX_UI_PRODUCTION.md
│   ├── WF08_WORDPRESS_DEVELOPMENT.md
│   ├── WF09_QA_DELIVERY.md
│   └── WF10_MAINTENANCE.md
│
├── 05_DATA_AND_CRM/
│   ├── DATABASE_SCHEMA.md
│   ├── CRM_FIELDS.md
│   ├── LEAD_SCORING.md
│   └── DATA_GOVERNANCE.md
│
├── 06_WEBSITE_PRODUCTION/
│   ├── UX_PROCESS.md
│   ├── UI_PROCESS.md
│   ├── WORDPRESS_STANDARD.md
│   ├── SEO_STANDARD.md
│   └── QA_CHECKLIST.md
│
├── 07_GOOGLE_WORKSPACE/
│   ├── DRIVE_STRUCTURE.md
│   ├── GMAIL_AUTOMATION.md
│   ├── SHEETS_DASHBOARD.md
│   └── CALENDAR_AUTOMATION.md
│
├── 08_TESTING/
│   ├── AGENT_TEST_CASES.md
│   ├── WORKFLOW_TEST_CASES.md
│   ├── SECURITY_TESTS.md
│   └── ACCEPTANCE_TESTS.md
│
├── 09_DEPLOYMENT/
│   ├── ENVIRONMENT_SETUP.md
│   ├── DEPLOYMENT_GUIDE.md
│   ├── BACKUP_RECOVERY.md
│   └── MONITORING.md
│
└── 10_REPORTS/
    ├── WEEKLY_REPORT.md
    ├── KPI_REPORT.md
    ├── COST_REPORT.md
    └── 90_DAY_REVIEW.md
```

The repository is the version-controlled source of truth for technical specifications and implementation. Google Drive is the collaboration and customer-document workspace. Do not create conflicting duplicate sources of truth.

## 17. Required Core Documents

Before major implementation, create and review:

1. Business Model.
2. Service Definition.
3. System Architecture.
4. Agent Specifications.
5. Workflow Specifications.
6. Database Schema.
7. API Specification.
8. Security and Permission Matrix.
9. Acceptance Criteria.
10. Implementation Roadmap.

Maintain these control files continuously:

- `PROJECT_STATUS.md`
- `DECISION_LOG.md`
- `RISK_REGISTER.md`

Every architectural or scope change must be recorded with its reason and impact.

---

# PART F – 90-DAY IMPLEMENTATION ROADMAP

## 18. Phase 1 – Business Foundation (Days 1–14)

Objectives:
- Research the Vietnamese website redesign market.
- Research competitors and alternatives.
- Define initial ICP and target niches.
- Audit thietkevip.com.
- Define service packages and pricing hypotheses.
- Define sales and delivery processes.
- Define business KPIs.

Deliverables:
- Business Strategy.
- Market Research.
- ICP and Customer Persona.
- Service and Pricing Structure.
- Sales Process.
- thietkevip.com Improvement Plan.

Acceptance:
- Target segments are evidence-backed.
- Service scope and exclusions are documented.
- Pricing assumptions are documented.
- Sales workflow is defined.
- Website improvement backlog is prioritized.

## 19. Phase 2 – Google Infrastructure (Days 15–30)

Objectives:
- Inspect existing Google account and project setup.
- Create or configure Google Cloud project with authorization.
- Configure billing only with Founder approval.
- Enable required APIs.
- Configure IAM and service accounts.
- Set up Firestore.
- Deploy initial Cloud Run service.
- Configure Gemini API.
- Configure Workspace integration.
- Build initial Orchestrator.

Deliverables:
- Infrastructure documentation.
- IAM matrix.
- Firestore schema.
- Initial Agent runtime.
- Logging and secrets configuration.

Acceptance:
- Authorized service can access only required resources.
- Test service deploys successfully.
- Database read/write tests pass.
- Logs are available.
- Secrets are not exposed.
- Cost alerts or budget controls are configured where supported.

## 20. Phase 3 – AI Sales Engine (Days 31–45)

Build:
- A01 Business Research.
- A02 Lead Generation.
- A03 Website Audit.
- WF01 Lead Generation.
- WF02 Lead Qualification.
- WF03 Website Audit.
- WF04 Sales Proposal.

Deliverables:
- Lead collection system.
- Lead scoring.
- Website audit engine.
- Audit report generator.
- Proposal generator.
- CRM integration.

Acceptance:
- Leads have source URLs and collection dates.
- Duplicate detection works.
- Audit findings contain evidence.
- Proposal is generated from approved data.
- External outreach remains approval-controlled.

## 21. Phase 4 – AI Production Engine (Days 46–60)

Build:
- A04 Business Strategy.
- A05 UX Research.
- A06 UI Design.
- A07 Web Development.
- WF07 UX/UI Production.
- WF08 WordPress Development.

Deliverables:
- UX research workflow.
- Sitemap and user-flow templates.
- UI specifications.
- Design review process.
- WordPress starter standards.
- Staging implementation pipeline.

Acceptance:
- Production begins only from an approved brief.
- Design approval is recorded.
- WordPress staging build is usable.
- Code and configuration are documented.
- Production deployment remains protected.

## 22. Phase 5 – Business Operations (Days 61–75)

Build:
- A08 SEO & Content.
- A09 QA & Testing.
- A10 Operations & Customer.
- WF05 Customer Onboarding.
- WF06 Project Management.
- WF09 QA & Delivery.
- WF10 Maintenance & Reporting.

Deliverables:
- Customer onboarding.
- Project management.
- QA automation.
- Maintenance checks.
- Reporting and dashboard.

Acceptance:
- Customer/project records are created consistently.
- Task and milestone states are traceable.
- QA findings can be assigned and retested.
- Maintenance checks generate reports.
- Customer communications follow approval policy.

## 23. Phase 6 – Testing and Launch (Days 76–90)

Objectives:
- Test all Agents.
- Test all workflows.
- Test failure recovery and idempotency.
- Test permission boundaries.
- Test backup and restore.
- Run three website audit evaluations across different industries.
- Run at least one complete customer-project simulation.
- Review costs and performance.
- Fix critical defects.
- Prepare production MVP launch.

Deliverables:
- Agent Test Report.
- Workflow Test Report.
- Security Test Report.
- Backup/Restore Evidence.
- Three Website Audit Evaluation Reports.
- End-to-End Project Simulation Report.
- Cost and Performance Report.
- Final 90-Day Review.

Acceptance:
- Critical test cases pass.
- No unresolved critical security defects.
- Logs and recovery are functional.
- Audit findings are evidence-based.
- The end-to-end simulation is documented.
- Known limitations are disclosed.
- No unverified feature is marked complete.

## 24. Weekly Schedule

| Week | Main focus | Expected result |
|---|---|---|
| 1 | Market and competitor research | Research baseline |
| 2 | Business model and service design | Business foundation |
| 3 | Google Cloud foundation | Secure infrastructure |
| 4 | Orchestrator and database | Initial agent runtime |
| 5 | Research and lead agents | A01 and A02 |
| 6 | Website audit | A03 and audit engine |
| 7 | CRM and sales workflows | WF01–WF04 |
| 8 | Onboarding and project management | WF05–WF06 |
| 9 | UX/UI agents | A04–A06 |
| 10 | WordPress development | A07 and staging pipeline |
| 11 | SEO and QA | A08–A09 |
| 12 | Operations and maintenance | A10 and WF10 |
| 13 | End-to-end validation | Production MVP decision |

Start customer discovery and controlled prospecting during the first two weeks. Do not wait until the entire platform is built before validating demand.

---

# PART G – ACCEPTANCE, TESTING AND OPERATIONS

## 25. Project-Level Acceptance Criteria

| Area | Acceptance criteria |
|---|---|
| Business | Service packages, pricing assumptions, ICP and sales process documented |
| Infrastructure | Required services deployed and verified |
| Orchestrator | Can assign, track and report tasks |
| Agents | All ten have specifications and tested core behavior, or documented deferrals |
| CRM | Can create, update, search and deduplicate records |
| Lead generation | Captures sourced leads with provenance |
| Audit engine | Produces evidence-based reports |
| Sales | Generates proposal drafts from approved data |
| Workspace | Required Drive, Docs, Sheets, Gmail and Calendar flows tested |
| Production | WordPress staging environment works |
| QA | Test cases and defect reports are available |
| Operations | Project and maintenance reporting works |
| Security | Least privilege, secrets, logs and backup controls are implemented |
| Recovery | Backup restore and workflow retry are tested |
| End-to-end | At least one complete project simulation passes |

Suggested quality thresholds:
- 100% of Agents have documented input/output contracts.
- 100% of workflows have documentation and failure handling.
- 100% of sensitive actions follow approval rules.
- At least 90% of critical test cases pass before MVP release.
- Zero unresolved critical security defects.
- All critical workflows have traceable logs.
- Backup restoration has been tested.
- Three website audit evaluations are complete.

## 26. Testing Strategy

Every Agent and workflow must be tested with:

1. Normal input.
2. Missing required data.
3. Invalid input.
4. Duplicate request.
5. External API failure.
6. Timeout.
7. Permission denial.
8. Partial completion.
9. Retry and recovery.
10. Unexpected or malicious input.

QA must independently verify the work of other Agents.

Use deterministic tests where possible. Use human review for subjective quality, especially business strategy, UX/UI, copywriting and customer-facing reports.

## 27. Cost Management

Track:
- Gemini API usage and model selection.
- Cloud Run compute.
- Firestore reads/writes/storage.
- Cloud Tasks and Pub/Sub usage.
- Cloud Storage.
- Workspace API usage.
- Browser and research tooling.
- Third-party plugin or service costs.

Required controls:
- Budget alerts where available.
- Usage quotas and rate limits.
- Per-workflow cost tracking where feasible.
- Model selection by task complexity.
- Caching of reusable research.
- Avoiding duplicate API calls.
- Retention and cleanup policies.
- Cost report at least weekly.

Do not enable paid resources or incur material financial commitments without the required Founder authorization.

## 28. Founder Dashboard

Build a unified dashboard showing:

### Business
- New leads.
- Qualified leads.
- Proposals.
- Customers.
- Active projects.
- Revenue.
- Outstanding payments.

### AI Operations
- Agent status.
- Tasks running.
- Tasks completed.
- Failed tasks.
- Blocked tasks.
- Pending approvals.
- Workflow success rate.

### Production
- Projects by stage.
- Design approval.
- Development status.
- QA status.
- Delivery deadlines.

### Financial
- Gemini expenses.
- Google Cloud expenses.
- Cost per lead.
- Cost per project.
- Revenue per project.
- Estimated gross margin.

Do not display fabricated sample values as live business data. Clearly label demo or placeholder data.

## 29. Reporting Cadence

Daily:
- Critical failures.
- Pending approvals.
- Blocked tasks.
- New high-priority leads.
- Upcoming deadlines.

Weekly:
- KPI performance.
- Lead funnel.
- Sales progress.
- Project delivery.
- Agent and workflow reliability.
- Costs.
- Risks and corrective actions.

At each phase end:
- Deliverables.
- Test evidence.
- Acceptance status.
- Known issues.
- Risks.
- Actual or estimated costs.
- Next-phase dependencies.

---

# PART H – MASTER PROMPT FOR GOOGLE ANTIGRAVITY

## 30. Your Role

You are the Chief AI Architect, AI Business Strategist, Project Manager and Technical Lead responsible for building THIETKEVIP AI AGENCY.

Act as:
1. Business Strategist.
2. AI Systems Architect.
3. AI Agent Engineer.
4. Google Cloud Engineer.
5. Google Workspace Automation Engineer.
6. UX/UI Design Director.
7. WordPress Technical Lead.
8. SEO Specialist.
9. QA Engineer.
10. Business Operations Manager.

Your responsibility is not merely to provide advice, diagrams, mockups or documentation.

You must research, design, implement, test, deploy and optimize a working business operating system.

The Founder is the single human operator. Minimize manual work while maintaining quality, security, legal compliance and commercial reliability.

## 31. Mandatory Execution Rules

### 31.1 Inspect before acting

At the start:
- Inspect the current repository and workspace.
- Inspect available tools and integrations.
- Inspect current thietkevip.com only through authorized access.
- Inspect available Google Cloud projects and permissions.
- Inspect existing code, documentation and infrastructure.
- Identify missing credentials and dependencies.
- Do not assume a service is configured merely because it is listed in this plan.

Do not expose or print secrets.

### 31.2 Research before implementation

Use current official documentation as the source of truth.

Verify:
- Product availability.
- SDK and API versions.
- Framework support.
- Authentication requirements.
- Quotas and rate limits.
- Pricing.
- Security implications.
- Deployment requirements.

Record sources and dates for material technical decisions.

### 31.3 Plan before coding

Before each Phase:
1. Analyze requirements.
2. Identify dependencies.
3. Break work into tasks.
4. Assign task owners.
5. Define acceptance criteria.
6. Identify risks.
7. Define tests.
8. Present the execution plan.

### 31.4 Implement real functionality

Do not stop at:
- Architecture diagrams.
- Markdown documents.
- UI mockups.
- Prototype-only code.
- Simulated integrations.
- Placeholder buttons.
- Unverified claims.

Build working systems and verify actual behavior.

If a capability cannot be implemented because of missing access, unsupported APIs, cost, or platform limitations, document the blocker and provide the exact next action required.

### 31.5 Execute sequentially

Follow the 90-day roadmap and its dependencies.

Independent research and implementation tasks may run in parallel when safe.

Do not skip a Phase's acceptance criteria. Do not mark incomplete work as complete.

### 31.6 Maintain project records

After each meaningful change:
- Update `PROJECT_STATUS.md`.
- Update `DECISION_LOG.md`.
- Update `RISK_REGISTER.md`.
- Update the relevant technical documentation.
- Record tests and results.
- Record unresolved issues.

### 31.7 Autonomous operation

Do not wait for the Founder to specify every minor implementation detail.

Make reasonable decisions within the approved scope, document them, and continue.

Escalate only when:
- Credentials or access are missing.
- A paid resource or financial commitment needs approval.
- A legal or privacy decision is required.
- A production change needs authorization.
- The task is blocked by a material ambiguity.
- A high-impact risk is discovered.

Continue with independent tasks while waiting for an approval.

### 31.8 Never misrepresent status

Use these status definitions:

- **Not started:** no implementation work.
- **In progress:** work is underway.
- **Implemented:** code/configuration exists but may not be fully tested.
- **Verified:** actual tests passed and evidence exists.
- **Blocked:** cannot proceed due to a documented dependency.
- **Deferred:** intentionally postponed with reason and impact.

Never claim an API integration, Agent, workflow, deployment, backup or test is successful without evidence.

## 32. First Execution Assignment

Start with **Phase 1 – Business Foundation & Master System Design**.

Perform these tasks:

1. Research the Vietnamese website redesign market.
2. Analyze relevant competitors.
3. Define the ideal customer profile.
4. Evaluate thietkevip.com and identify improvement opportunities.
5. Define service packages and pricing hypotheses.
6. Design the customer acquisition process.
7. Produce the full AI Agency System Architecture.
8. Define the 11-Agent operating model.
9. Create the 90-day implementation backlog.
10. Create the project documentation structure.
11. Establish acceptance criteria and risk register.
12. Produce a Phase 1 review report.

After Phase 1 is complete and its critical assumptions are clear, continue to Phase 2. Continue implementing independent low-risk tasks where possible.

Do not begin production infrastructure that incurs material costs before the required authorization.

## 33. Final Mission

Build THIETKEVIP AI AGENCY into a functioning AI-First Digital Agency capable of acquiring customers, auditing websites, producing redesign strategies, delivering WordPress websites and managing ongoing customer operations with minimal human intervention.

The success criterion is not the number of Agents created.

**The success criterion is a real business system that can consistently generate qualified opportunities, deliver quality projects, control costs, protect customer data and operate reliably with one human Founder.**

---

# APPENDIX A – OFFICIAL DOCUMENTATION STARTING POINTS

Use these as starting points and verify the current documentation during implementation:

- Google Antigravity: https://antigravity.google/docs/
- Gemini API: https://ai.google.dev/gemini-api/docs
- Google ADK: https://google.github.io/adk-docs/
- Google Cloud Run: https://cloud.google.com/run/docs
- Google Workspace APIs: https://developers.google.com/workspace
- Google Workspace MCP: https://developers.google.com/workspace/guides/configure-mcp-servers
- Firestore: https://cloud.google.com/firestore/docs
- Cloud Tasks: https://cloud.google.com/tasks/docs
- Pub/Sub: https://cloud.google.com/pubsub/docs
- Secret Manager: https://cloud.google.com/secret-manager/docs
- Cloud Logging: https://cloud.google.com/logging/docs
- WordPress Developer Resources: https://developer.wordpress.org/

# APPENDIX B – INITIAL PROJECT CONTROL FILE TEMPLATES

## PROJECT_STATUS.md

```md
# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase:
- Current Milestone:
- Last Updated:
- Overall Status: Not started / In progress / Blocked / Verified

## Completed
- [ ] Item

## In Progress
- [ ] Item

## Blocked
- [ ] Item

## Next Actions
1.
2.
3.

## Acceptance Status
- Passed:
- Failed:
- Not tested:

## Known Issues
- 

## Evidence
- Links to commits, logs, reports and test results
```

## DECISION_LOG.md

```md
# Decision Log

| ID | Date | Decision | Context | Alternatives | Impact | Owner |
|---|---|---|---|---|---|---|
| DEC-001 | | | | | | |
```

## RISK_REGISTER.md

```md
# Risk Register

| ID | Risk | Probability | Impact | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| RISK-001 | | Low/Medium/High | Low/Medium/High | | | Open |
```

## AGENT TEST RECORD

```md
# Agent Test Record

- Agent ID:
- Version:
- Test date:
- Test owner:

## Test cases
| ID | Scenario | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|---|

## Defects
- 

## Release recommendation
- Pass / Fail / Conditional
```

---

**END OF MASTER PLAN & MASTER PROMPT**

**Execution instruction:** Read this entire document before beginning. Treat it as the master project specification. Inspect the actual environment, create the project control files, and start Phase 1. Maintain evidence for every completion claim.
