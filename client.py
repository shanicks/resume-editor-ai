import time

from celery.result import AsyncResult

from worker import ai_call, app

time.sleep(5)
prompt = input("Enter your prompt: ")
result_future = ai_call.delay(prompt)
result = AsyncResult(result_future.id, app=app)

print("Submitted task")

print(result.state)
# print(result.get())  # This would block the program until task is processed

while True:
    # if result.state == 'SUCCESS':
    if result.ready():
        print(result.get())
        break
    else:
        print(result.state)
        time.sleep(1)
