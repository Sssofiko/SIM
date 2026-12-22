# Repository instructions — Security Incident Manager

## Project identity and boundaries
- This is a **standalone educational project** for the university course «Безопасность ВС». It is **not related to the student's professional work**. Do not import corporate data, real incidents, logs, credentials, or professional workflows.
- Application: a small and explainable web-based **security incident tracking** system using synthetic data. The topic is only a convenient educational example.
- Primary goal: fully and reproducibly meet the course's microservices, data, network security, and reliability assignments; simplicity and ability to demonstrate behavior matter more than sophisticated features.
- Detailed agreed requirements and architectural proposal: **read `docs/PROJECT_CONTEXT.md` before planning or coding**. Original midterm assignment: `source_materials/assignment_original.docx`. The user's additional detailed assignments 1–6 are transcribed into `docs/PROJECT_CONTEXT.md`; the sixth assignment and seminar are distinguished in `docs/assignment-6.md`.
- The course has 10 assignments; only assignments 1–6 are currently known. Do not invent requirements for 7–10.

## Engineering approach
- Work incrementally by assignment: 1) project description; 2) runnable Docker Compose and Hello World; 3) real DB/cache/broker integrations and UI; 4) network segmentation AND explicit Firewall rules; 5) fault tolerance and verified DB backup/restore; 6) multiple request-serving pods/VMs, HAProxy balancing between them, and a configured and executed load test.
- Preferred compact stack: HTML/CSS/JS frontend behind Nginx; Python FastAPI API; Python worker (separate container, can share Python package/image with API); PostgreSQL; Redis; RabbitMQ; Docker Compose. Prefer standard libraries and a small number of well-understood dependencies.
- Core screens: incident list/dashboard, create/details/edit incident, audit history. Seed with **fictional** sample incidents.
- API must support create/read/update/delete (demonstrate SQL INSERT, SELECT, UPDATE, DELETE), plus health and hello routes. Include a separate SQL schema creation file.
- On write: database write -> invalidate/update relevant cache -> publish event to broker. On read: cache first -> database on miss -> populate cache. Broker consumer must actually process and acknowledge an event. Explain ordering, eventual consistency and failure limitations; consider outbox/idempotency for the reliability stage.
- Explicit Docker network segments and an enforceable Firewall policy are distinct requirements. Demo allow/deny, list all actual rules, and block a previously valid API-to-DB connection to show a reproducible application error. Design for Docker Desktop/macOS vs Linux environment differences; do not pretend to have applied host firewall rules if not possible.
- HA stage: demonstrate actual DB primary-to-standby failover and RabbitMQ leadership failover, not mere container auto-restart. A candidate approach is Patroni + PostgreSQL + HAProxy + etcd, and RabbitMQ cluster using quorum queues; select realistic topology and document single points of failure. Test DB backup **and** restore. Plan for graceful Redis failure. Do not claim HA works until verified.
- Assignment 6: the existing HAProxy routes PostgreSQL connections only; it does not demonstrate balancing HTTP requests between API instances. The seminar's minikube/HPA/Istio exercise is supplemental material, not the forwarded project's three-point minimum. Do not claim that plain Compose containers are Kubernetes pods or separate VMs. Show actual routing to multiple instances and measured load-test results before claiming completion.
- Document and justify MTBF, MTTR, SLO, and the user's separate `CLI` terminology, whose meaning is **unconfirmed**; do not silently replace CLI with SLO. RTO/RPO may be proposed as additional metrics.
- Keep `README.md` with exact start, teardown, and demo commands; `.env.example` without secrets; minimal tests and evidence of actual runs. Ensure passwords are never committed.
- Do not add ML, SIEM integrations, real-time attack detection, external notifications, role management, analytics, or other scope creep unless later explicitly requested.
- Don't overengineer. The instructor evaluates understanding, repeatability, architecture and demonstrated scenarios—not aesthetics or code complexity.
- In each phase, report files created, commands actually run, tests actually passed/failed, blockers, and how to demonstrate the corresponding assignment. Be truthful about unverifiable features.
- Use Russian for explanations, comments/docs as appropriate; code identifiers can be English.

## Milestones and evidence
- Source document: materials due **15 Nov 2026 by 17:00** (presentation with description/components/screenshots for minimal scenarios, code link/archive, online application URL only if published). In-person midterm in mid-November: show deployed running web app, build/deploy, and functions; **5 minutes individually** or **2 minutes per group member**. Final in-person in second half of December. Maximum midterm 10 points, plagiarism penalized.
- Individual/team format is **not yet decided**; do not assert a team roster.
- Treat original document and detailed user-supplied tasks as cumulative requirements. When they differ, note rather than silently resolve.
