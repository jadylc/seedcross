# syntax=docker/dockerfile:1
FROM python:3.10-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /code/seedcross
COPY requirements.txt /code/seedcross/
RUN pip install -r requirements.txt
COPY . /code/seedcross/

# Remove login requirement from all views
RUN sed -i 's/^@login_required$/# @login_required/g' crseed/views.py

# Copy startup script
COPY dockerstart.sh /code/seedcross/dockerstart.sh
RUN chmod +x /code/seedcross/dockerstart.sh

EXPOSE 8019
ENTRYPOINT ["/code/seedcross/dockerstart.sh"]
