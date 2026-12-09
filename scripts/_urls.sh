#!/usr/bin/env bash
for u in \
  "https://raw.githubusercontent.com/facebookresearch/flores/main/flores200/dataset/flores200_dataset.tar.gz" \
  "https://raw.githubusercontent.com/facebookresearch/flores/main/flores200/flores200_dataset.tar.gz" \
  "https://github.com/facebookresearch/flores/raw/main/flores200/dataset/flores200_dataset.tar.gz" \
  "https://raw.githubusercontent.com/openlanguagedata/flores/main/flores200_dataset.tar.gz"
do
  echo "== $u"
  curl -sIL --max-time 20 "$u" | grep -iE 'HTTP/|content-length' | tail -3
done
