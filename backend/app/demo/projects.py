"""Text of the six demo projects. The titles match app/ai/mock_scripts.py."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoProject:
    title: str
    team: str
    description: str
    file_type: str  # pdf, docx or pptx
    sections: tuple[str, ...]
    github_url: str | None = None  # built-in demo repositories, see app/demo/repositories.py


PROJECTS: tuple[DemoProject, ...] = (
    DemoProject(
        "Smart Campus Energy Monitor", "Watt Watchers",
        "Low-cost sensors and a dashboard that show where a campus wastes electricity.", "pdf",
        (
            "Problem Relevance: Lecture halls on our campus stay lit and cooled for hours after the last "
            "class. The facilities office sees only one monthly bill for each block, so nobody knows which "
            "rooms cause the waste.",
            "Innovation: The system learns the timetable of each room and raises an alert only when power "
            "use does not fit the timetable. Existing meters report totals, but they do not connect usage "
            "with room bookings.",
            "Technical Implementation: ESP32 boards with clamp sensors publish readings over MQTT every ten "
            "seconds. A FastAPI service stores them in PostgreSQL and compares each room with its booking "
            "calendar. The team wrote 42 automated tests for the alert rules.",
            "Usability: The dashboard uses a floor plan with three colours, so staff can find a problem room "
            "without reading a table. Alerts can be confirmed with one tap on a phone.",
            "Presentation: The report contains an architecture diagram, a wiring diagram and a short demo "
            "script that repeats the main alert scenario.",
            "Impact: During a two-week trial in five rooms, staff switched off unused equipment 31 times. "
            "The hardware cost was about 900 rupees for each room. Questions about the trial can be sent "
            "to Team Watt Watchers through Demo Student at student@duallens.test.",
        ),
        "https://github.com/dual-lens--demo/campus-energy-monitor",
    ),
    DemoProject(
        "Rural Telehealth Connect", "Village Vitals",
        "Offline-first doctor consultations for villages with weak mobile networks.", "docx",
        (
            "Problem Relevance: Many village health workers have only an unstable 2G connection, so normal "
            "video consultation apps stop working in the middle of a call.",
            "Innovation: Consultations are recorded as small voice and photo packets that are sent whenever "
            "the network returns. Doctors answer in the same thread, so a live call is never required.",
            "Technical Implementation: The Android app keeps an encrypted local queue and synchronises it "
            "with conflict-free merge rules. The server is written in Go and stores attachments separately "
            "from patient records.",
            "Usability: Every screen works with icons and recorded voice prompts in Telugu and Hindi. Three "
            "health workers completed a test consultation without any training.",
            "Presentation: The document explains the network problem first and then follows one patient case "
            "from the symptom to the prescription.",
            "Impact: One health centre with four workers tested the app for ten days and sent 58 "
            "consultations, of which 53 received an answer on the same day. The pilot was supervised by the "
            "Dual Lens Institute of Technology.",
        ),
    ),
    DemoProject(
        "Crop Disease Scanner", "Leaf Logic",
        "A phone app that recognises common tomato and chilli leaf diseases without internet.", "pptx",
        (
            "Problem Relevance: Farmers in our district often wait several days for an expert visit, and leaf "
            "diseases spread to the whole field during that time.",
            "Innovation: The app explains its answer by marking the leaf area that influenced the result, so "
            "the farmer can compare it with the real leaf.",
            "Technical Implementation: We trained a MobileNet image classifier on public leaf photos and "
            "converted it to run on the phone. Accuracy on our own 120 field photos has not been measured "
            "completely yet.",
            "Usability: The camera screen has one large button and gives spoken advice. Older phones need "
            "about four seconds for one photo.",
            "Presentation: The slides show the user journey, two example diagnoses and the limits of the "
            "current model.",
            "Impact: Early treatment can reduce pesticide use, because only infected plants are treated. Two "
            "farmers agreed to test the next version.",
        ),
    ),
    DemoProject(
        "Accessible Exam Reader", "Open Pages",
        "A secure reader that lets visually impaired students take written exams independently.", "pdf",
        (
            "Problem Relevance: Visually impaired students at our university depend on a human scribe for "
            "every exam, and scribes are often not available for technical subjects.",
            "Innovation: The reader speaks mathematical formulas in a structured way and lets the student "
            "move inside a formula step by step. Common screen readers skip formulas or read them as images.",
            "Technical Implementation: Question papers are converted to MathML and read with a local speech "
            "engine, so the exam computer needs no internet. The application locks the device during the exam "
            "and saves answers every five seconds to two places.",
            "Usability: All functions work with eight keys, and the keys were chosen together with four "
            "visually impaired students. Each of them finished a practice paper without help.",
            "Presentation: The report includes recordings of the practice sessions, a keyboard map and clear "
            "answers to the questions of the exam office.",
            "Impact: The exam office has approved a trial with 12 students in the next semester. The software "
            "runs on existing laboratory computers without extra cost.",
        ),
        "https://github.com/dual-lens--demo/exam-reader",
    ),
    DemoProject(
        "Flood Alert Mesh Network", "River Radio",
        "Solar-powered radio nodes that warn villages about rising water without mobile coverage.", "docx",
        (
            "Problem Relevance: Mobile towers near the river failed during the last flood, exactly when the "
            "warning messages were needed.",
            "Innovation: Each node passes warnings to its neighbours by LoRa radio, so a message still "
            "arrives when some nodes are damaged.",
            "Technical Implementation: The nodes measure the water level with an ultrasonic sensor and send a "
            "signed message of 24 bytes. A simulation with 30 nodes delivered 96 percent of the messages when "
            "one third of the nodes were switched off.",
            "Usability: A node shows its state with one coloured lamp and a siren. Volunteers can replace the "
            "battery without tools.",
            "Presentation: The report compares three radio technologies in one table and explains why LoRa "
            "was selected.",
            "Impact: Two prototype nodes have run for three weeks on solar power. One node costs about 1800 "
            "rupees, which a village council can pay.",
        ),
        "https://github.com/dual-lens--demo/flood-mesh-firmware",
    ),
    DemoProject(
        "Campus Lost and Found AI", "Finders",
        "Matches photos of lost and found items on campus and helps owners to prove ownership.", "pdf",
        (
            "Problem Relevance: The security office keeps found items in a paper register, so students have "
            "to visit the office again and again to ask for their property.",
            "Innovation: The system compares photos and descriptions of lost and found items and suggests the "
            "five most similar ones. The owner must answer a question about a hidden detail.",
            "Technical Implementation: Image and text features are calculated with an open model and stored "
            "in a small vector index. The web application is written with Django and has role-based access "
            "for the security staff.",
            "Usability: Reporting an item takes three steps and works on every phone browser. The staff view "
            "shows the storage shelf of each item.",
            "Presentation: The document gives a short overview, screenshots of every step and an honest list "
            "of open problems.",
            "Impact: We entered 64 items from the paper register for a test, and 11 of them were matched with "
            "a student report.",
        ),
        "https://github.com/dual-lens--demo/lost-and-found",
    ),
)
