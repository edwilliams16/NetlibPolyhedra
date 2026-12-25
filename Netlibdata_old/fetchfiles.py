from urllib.request import urlretrieve
for i in range(142):
    filename = '/Users/ed/Documents/freecadmodels/Netlibdata/poly' +str(i) +'.txt'
    url = ('https://netlib.org/polyhedra/' + str(i))
    urlretrieve(url, filename)
