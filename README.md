---
layout: default
title: Home
permalink: /
---

The control-toolbox ecosystem gathers Julia packages for mathematical control and applications. It is an outcome of a research initiative supported by the [Inria Centre at Université Côte d'Azur](https://www.inria.fr/en/inria-centre-universite-cote-azur) and the [Labex CIMI (Centre International de Mathématiques et Informatique de Toulouse) at Université de Toulouse](https://www.cimi.univ-toulouse.fr/fr/) and a sequel to previous developments, notably [Bocop](https://www.bocop.org) and [Hampath](https://gitlab.inria.fr/ct/hampath/-/blob/master/README.md). See also: [ct gallery](https://ct.gitlabpages.inria.fr/gallery).

## Packages

The ecosystem is built around three packages: one to model and solve optimal control problems, one to describe them, and one to collect them.

<div class="packages">
    <div class="package">
        <h3>OptimalControl.jl</h3>
        <p>The root package: model and solve optimal control problems, by direct and indirect methods, on CPU and GPU.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControl.jl">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControl.jl">Repository</a></p>
    </div>
    <div class="package">
        <h3>OptimalControlModels.jl</h3>
        <p>Describe optimal control problems, quantum control models included, with a functional API or an abstract syntax close to the mathematics. A model says nothing about how the problem is solved, so that any solver or tool can use it.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControlModels.jl">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControlModels.jl">Repository</a></p>
    </div>
    <div class="package">
        <h3>OptimalControlProblems.jl</h3>
        <p>A collection of optimal control problems for testing and benchmarking, with OptimalControl, JuMP and ModelingToolkit.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControlProblems.jl">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControlProblems.jl">Repository</a></p>
    </div>
</div>

## Getting started

To solve your first optimal control problem with [OptimalControl.jl](https://github.com/control-toolbox/OptimalControl.jl), please check its [documentation](https://control-toolbox.org/OptimalControl.jl/stable/): the home page models, solves and plots a basic example in a few lines.

## Partners and Fundings

<div class="partners">
    <div class="logo"><a href="https://www.univ-toulouse.fr"><img id="partner" align="left" src="assets/img/logo-univ-toulouse.png" /></a></div>
    <div class="logo"><a href="https://www.cimi.univ-toulouse.fr/en"><img id="partner" align="left" src="assets/img/logo-cimi.png" /></a></div>
    <div class="logo"><a href="https://www.irit.fr"><img id="partner" align="left" src="assets/img/logo-irit.png" /></a></div>
    <div class="logo"><a href="https://www.cnrs.fr"><img id="partner" align="left" src="assets/img/logo-cnrs.svg" /></a></div>
    <div class="logo"><a href="https://math.univ-cotedazur.fr"><img id="partner" align="left" src="assets/img/logo-ljad.jpeg" /></a></div>
    <div class="logo"><a href="https://www.inria.fr"><img id="partner" align="left" src="assets/img/inria.svg" /></a></div>
    <div class="logo"><a href="https://www.univ-cotedazur.fr"><img id="partner" align="left" src="assets/img/Logo-univ-nice-cote-dazur.svg" /></a></div>
    <div class="logo"><a href="https://anr.fr"><img id="funding" align="left" src="assets/img/anr-logo.jpg" /></a></div>
    <div class="logo"><a href="https://pde-ai.math.cnrs.fr"><img id="funding" align="left" src="assets/img/fr2030ia.png" /></a></div>
</div>
