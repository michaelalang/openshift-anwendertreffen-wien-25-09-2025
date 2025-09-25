FROM quay.io/fedora/fedora as base

RUN dnf -y install --setopt=tsflags=nodocs --setopt=install_weak_deps=0 --nodocs\
      python3.13-devel autoconf automake bzip2 gcc-c++ gd-devel gdb git libcurl-devel \
      libpq-devel libxml2-devel libxslt-devel lsof make mariadb-connector-c-devel \
      openssl-devel patch procps-ng npm redhat-rpm-config sqlite-devel unzip wget which zlib-devel \
      python3.13-pip ; \
      yum -y clean all --enablerepo='*'

FROM base as builder
COPY requirements.txt /tmp/requirements.txt
RUN dnf -y --setopt=install_weak_deps=0 --nodocs --use-host-config \
      --installroot /output \
      install \
      glibc glibc-minimal-langpack libstdc++ \
      bash curl jq \
      python3.13 python3.13-requests python3.13-dateutil python3.13-packaging libpq ; \
      yum -y clean all --enablerepo='*'

RUN pip3.13 install --prefix=/usr --root /output -r /tmp/requirements.txt

FROM scratch 

COPY --from=builder /output / 
COPY app.py /opt/app/app.py
COPY tracing.py /opt/app/tracing.py
COPY consume-kafka.py /opt/app/consume-kafka.py
COPY traceid /usr/bin/traceid

USER 1001
WORKDIR /opt/app
ENV PYTHON_PATH=/opt/app
ENTRYPOINT [ "/bin/bash" ]
