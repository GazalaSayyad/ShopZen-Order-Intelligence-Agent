"""
substitute_deploy.py
Replaces ${GOOGLE_CLOUD_PROJECT} and ${GOOGLE_CLOUD_LOCATION} placeholders
in deployment.yaml and writes deployment_final.yaml — ready for kubectl apply.

Run from project root:
    python substitute_deploy.py
"""

PROJECT  = "crested-timer-491110-v7"
LOCATION = "us-central1"

with open("deployment.yaml", "r") as f:
    content = f.read()

content = content.replace("${GOOGLE_CLOUD_LOCATION}", LOCATION)
content = content.replace("${GOOGLE_CLOUD_PROJECT}",  PROJECT)

with open("deployment_final.yaml", "w") as f:
    f.write(content)

print(f"✅ deployment_final.yaml created")
print(f"   Image: {LOCATION}-docker.pkg.dev/{PROJECT}/order-agent-repo/order-agent:latest")
print()
print("Next commands:")
print("   kubectl apply -f deployment_final.yaml")
print("   kubectl apply -f hpa.yaml")
