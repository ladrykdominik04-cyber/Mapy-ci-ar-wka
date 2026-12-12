#!/bin/bash
curl -sL https://opendata.apps.mow.vlaanderen.be/tn-its/rest/dataset -o be.xml
for u in $(grep -oE 'dataset/[0-9a-f-]{36}' be.xml | head -2; grep -oE 'dataset/[0-9a-f-]{36}' be.xml | tail -2); do echo "=== BE $u"; curl -sL -m 60 "https://opendata.apps.mow.vlaanderen.be/tn-its/rest/$u" | tr -s ' \n' ' ' | head -c 2500; echo; done
echo "=== GB"; curl -sL -o l.xlsx "https://s3-eu-west-1.amazonaws.com/roads.data.tfl.gov.uk/BridgesRestrictions/height-restrictions-in-london.xlsx"; pip install -q openpyxl; python3 -c "
import openpyxl; w=openpyxl.load_workbook('l.xlsx',read_only=True)
for s in w.worksheets:
    print(s.title)
    for i,r in enumerate(s.iter_rows(values_only=True)):
        print(r)
        if i>5: break"
echo "=== FR"; for q in 'limitation tonnage' 'limitation gabarit' 'restriction poids lourds' 'hauteur limitee'; do curl -sL "https://www.data.gouv.fr/api/1/datasets/?q=$(echo $q|sed 's/ /+/g')&page_size=50" | jq -r '.data[]|select(.title|test("onnage|abarit|oids|auteur";"i"))|"\(.id) | \(.title) | \(.organization.name) | \([.resources[]|select(.format|test("geojson|json";"i"))|.url][0])"'; done | sort -u | grep -viE 'déchet|collect|SNCF|PLU|charte|fauchage|pêche|ADEME|VHU|convois|Guadeloupe' | head -40
