from jinja2 import Environment, FileSystemLoader

env = Environment(loader=FileSystemLoader("."))
template = env.get_template("report_template.html")

data = {
    "job_id": "Serenade OTS",
    "file": "test.sor",
    "contractor": "AIUT",
    "customer": "Valmet",
    "date": "11.04.2025",
    "operator": "Jaskot",

    "wavelength": 1550,
    "range": 500,
    "pulse": 20,
    "average": 15,

    "backscatter": 79.5,
    "loss_threshold": "Auto",
    "reflection_threshold": "Auto",
    "end_threshold": "Auto",
    "index": 1.465,
    "resolution": 0.256,

    "origin_location": "A",
    "origin_cable": "C1",
    "origin_fiber": "F1",

    "end_location": "B",
    "end_cable": "C2",
    "end_fiber": "F1",

    "comment": "Launch cable length 150 m",

    "trace_image": "trace.png",

    "event_a_location": "",
    "event_b_location": "",
    "event_distance": "",

    "event_a_loss": "",
    "event_b_loss": "",
    "event_ab_loss": "",

    "event_slope": "",

}

html = template.render(data)

with open("report.html", "w", encoding="utf-8") as f:
    f.write(html)
