## MODIFIED Requirements

### Requirement: Supported schematic format
Exporting a sheet, and exporting a sub-sheet file as the project, SHALL require schematics that keep their instance data on each symbol, as KiCad 7 and later save them. When a schematic in the export keeps its instance data only in a root-level `symbol_instances` list (KiCad 6), the export SHALL fail. The message SHALL name the file and tell the user to open and save the project in KiCad 9 or later. A whole-design export of a root schematic SHALL NOT be subject to this rule.

#### Scenario: KiCad 6 sheet
- **WHEN** a sheet export involves a schematic saved by KiCad 6
- **THEN** the export fails, naming the file and saying to save it in KiCad 9 or later, and no file is written
