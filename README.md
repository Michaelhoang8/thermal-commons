# Thermal Commons

Can you heat a house by pulling warmth out of freezing air? This lets you turn the weather down and find out, with real weather, real lab tests, and the bill at the end.

![A gingerbread house, a heat pump and a candy cane thermometer going down to minus 23](docs/images/heatpump.webp)

**Try it:** download [warm/index.html](warm/index.html) and open it. It's one file and it works offline.

## Too cold for a heat pump?

Each gumdrop is a kilowatt of heat. Purple ones come out of the cold air for nothing, yellow ones are the electricity that fetches them, and red ones are the backup heater. Tell it how much gas you burn and it works out how leaky your house is, then runs a whole year, hour by hour.

The same house, with an average pump, in four places:

|  | Coldest hour | Heat from the pump | Heat for each unit of electricity | Days it needed help | CO₂ saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calgary | −31° | 92% | 3.7 | 38 | 42% |
| Chicago | −23° | 98% | 4.0 | 14 | 54% |
| Golden, Colorado | −25° | 99% | 4.4 | 4 | 59% |
| San Francisco | 2° | 100% | 7.1 | 0 | 75% |

So the cold isn't really the problem. The price is: with gas as cheap as it is in Calgary, the pump there costs over twice as much to run. The page says what gas would have to cost for them to come out even, and when to switch from one to the other if you keep the furnace.

The pumps are real. It uses 6,093 lab results from Europe's certification scheme, each measured in the cold, down to −22° for about half of them.

## One office, every hour of a year

The other half runs EnergyPlus, the simulator the US Department of Energy makes for real buildings, on a small office in Calgary. Change the lights or the draughts, run the year again, and look at any hour of it.

![Gas used for heating in every hour of a year, with one day picked out below](docs/images/office.webp)

| Version | Electricity, kWh a year | Gas, kWh a year |
| --- | ---: | ---: |
| As built | 63,843 | 29,251 |
| Lights use 25% less | 58,995 | 31,173 |
| 40% fewer draughts | 63,652 | 26,533 |
| Both | 58,636 | 28,496 |

Better lights save electricity but use more gas, because the old ones were helping to heat the place. That's the sort of thing you only see by running the whole building.

There's a third page, at `/legacy/`, that shows heat spreading across a metal plate and races three ways of working it out.

## Run it

Python 3.13. Nothing to install just to look round.

```sh
python serve.py --port 8920
```

Then open <http://127.0.0.1:8920>. To run your own versions of the office, get the simulator first (about 250 MB):

```sh
python scripts/bootstrap_energyplus.py
```

<details>
<summary>Good to know</summary>

- The table uses a house that burns 120 GJ of gas a year in Calgary, 30 of it for hot water and cooking, with warm floors and a pump just big enough on its own at −12°. Move it somewhere warmer and it burns less. CO₂ uses Alberta's grid everywhere, 335 g a kWh, to keep it fair.
- Prices start at 12¢ a kWh and $4.50 a gigajoule. That's the energy alone, without delivery, so change them to yours.
- These pumps heat water for floors or radiators. Ones that blow warm air are tested differently and aren't in here.
- A pump is switched off below the coldest temperature it was tested at. Many real ones carry on.
- Weather files are typical years made of real months. A bad winter gets colder.
- Nobody built the office. It's a standard one used for comparing, so there's no real bill to check it against. EnergyPlus gave two warnings on every run, and the page shows them.

More detail: [how the office is set up](docs/MODEL_CONTRACT.md), [how the app works](docs/ARCHITECTURE.md), [running it](docs/RUNBOOK.md), [where everything came from](docs/PROVENANCE.md), [the metal plate](docs/LEGACY.md).

</details>

## Checking it

```sh
node --test tests/*.js warm/*.js
python warm/check_year.py
python -m unittest discover -s tests -p "test_*.py"
python scripts/verify_reference.py
```

- Every lab sheet also has the lab's own score for a whole cold year. Working that score out again from the few points on the sheet gets the middle one to within 1%, and 87 in 100 to within 2%.
- A second program, written separately, redoes 40 random years straight from the weather file and gets the same totals.
- Every hour, the heat that comes in is exactly the heat that leaks out.
- For the office, another script that shares no code with the app adds up all 8,760 hours again from EnergyPlus's own files.
- Stopping a run halfway never loses the last good one.

## Licences

Code: [MIT](LICENSE). Calgary weather: Natural Resources Canada, Open Government Licence. Other weather and the office: US Department of Energy, with EnergyPlus. Pump tests: Heat Pump Keymark sheets collected by [hplib](https://github.com/FZJ-IEK3-VSA/hplib), CC BY 4.0. Fonts: Leckerli One and M PLUS Rounded, OFL. [Details](docs/PROVENANCE.md).
