# Elastic cantilever

How far does the free end of a 4 m beam move under a 1 kN downward load?
Move the slider to see how the beam bends as the load increases in ten steps.

<div class="femora-embed femora-embed--cantilever">
  <iframe src="../../assets/tutorials/elastic-cantilever/index.html"
    title="Explore the cantilever deflection at each load step"></iframe>
</div>

## Define the beam

Use metres, newtons and pascals throughout. The beam runs along the global
$x$ axis. A negative tip load points down, along $-z$.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:configuration"
```

Give the beam a constant elastic section. The transformation aligns the
section’s local $z$ axis with global $z$.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:model"
```

## Create the mesh

Divide the beam into four equal elements. Assembling them gives you five
nodes, one at each metre along the beam.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:mesh"
```

## Fix one end and load the other

Restrain all three translations and all three rotations at $x=0$.
At the free end, put the force in the third entry of the load vector.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:load"
```

## Run the model

Add the load and the displacement recorder to the process before the static
analysis. Each step adds 100 N to the downward force.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:process"
```

Femora runs the analysis with its bundled FemoraX solver.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:run"
```

## Read the tip displacement

Open the recorder and request the vertical displacement history at the
free end. The last value corresponds to the full load.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:read"
```

The tip moves **0.800 mm downward**. For an elastic cantilever with a
point load $P$, beam theory gives $u_z(L) = PL^3/(3EI)$.

```python
--8<-- "examples/tutorials/elastic_cantilever.py:theory"
```

<link rel="stylesheet" href="../../stylesheets/femora-plot.css">
<script type="module" src="../../javascripts/femora-plot.js"></script>

=== "Deformed shape"

    At full load, the five nodes follow the curve $u_z(x) = Px^2(3L-x)/(6EI)$.

    <femora-plot src="../../assets/tutorials/elastic-cantilever/results.json" name="shape" size="standard">Vertical displacement decreases from zero at the support to −0.800 mm at the tip.</femora-plot>

=== "Load–displacement"

    Each 100 N increment moves the tip another 0.080 mm. Both axes show magnitudes.

    <femora-plot src="../../assets/tutorials/elastic-cantilever/results.json" name="load" size="standard">The ten load steps lie on a straight line ending at 0.800 mm and 1 kN.</femora-plot>

??? example "Run the same model with OpenSees"
    Export the model from Python.

    ```python
    model.export_to_tcl("cantilever.tcl")
    ```

    From the same directory, run OpenSees in a terminal.

    ```bash
    OpenSees cantilever.tcl
    ```

??? example "View the complete Python script"
    ```python
    --8<-- "examples/tutorials/elastic_cantilever.py:configuration"

    --8<-- "examples/tutorials/elastic_cantilever.py:model"

    --8<-- "examples/tutorials/elastic_cantilever.py:mesh"

    --8<-- "examples/tutorials/elastic_cantilever.py:load"

    --8<-- "examples/tutorials/elastic_cantilever.py:process"

    --8<-- "examples/tutorials/elastic_cantilever.py:run"

    --8<-- "examples/tutorials/elastic_cantilever.py:read"

    --8<-- "examples/tutorials/elastic_cantilever.py:theory"
    ```

**Try it yourself.** Double the length of the beam. How much farther
will the tip move? Use the $L^3$ term to predict the result before you run it.
