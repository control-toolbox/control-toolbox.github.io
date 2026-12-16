---
layout: home

hero:
  name: control-toolbox
  text: Julia tools for optimal control
  tagline: Packages for mathematical control and its applications, from modelling to direct and indirect solution methods, on CPU and GPU.
  image:
    light: /assets/img/ct-logo.svg
    dark: /assets/img/ct-logo-white.svg
    alt: control-toolbox logo
  actions:
    - theme: brand
      text: Get started
      link: "#packages"
    - theme: alt
      text: GitHub
      link: https://github.com/control-toolbox
---

<!-- Links: pages of control-toolbox.org open in the same tab, other sites in a new tab. Links
     to control-toolbox.org are written in HTML, because VitePress opens every full URL
     written in Markdown in a new tab. -->

<div class="ct-about">

## Packages

Three packages cover optimal control together: describe a problem, solve it, test on a collection of problems. They complement each other, and each of them can also be used on its own.

<div class="packages">
    <div class="package">
        <img class="package-logo" src="/assets/img/packages/OptimalControlModels.svg" alt="Logo of OptimalControlModels.jl">
        <h3>OptimalControlModels.jl</h3>
        <p><strong>The modeller.</strong> Describe optimal control problems, quantum control included, with a functional API or an abstract syntax close to the mathematics, for any solver or tool.</p>
        <p class="package-start">Start here to describe a problem, whatever the solver.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControlModels.jl" target="_self">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControlModels.jl" target="_blank" rel="noopener">Repository</a></p>
    </div>
    <div class="package">
        <img class="package-logo" src="/assets/img/packages/OptimalControl.svg" alt="Logo of OptimalControl.jl">
        <h3>OptimalControl.jl</h3>
        <p><strong>The solver.</strong> Solve optimal control problems by direct and indirect methods, on CPU and GPU, from a description close to the mathematics.</p>
        <p class="package-start">Start here to solve a problem: the home page of the documentation models, solves and plots a basic example in a few lines.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControl.jl" target="_self">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControl.jl" target="_blank" rel="noopener">Repository</a></p>
    </div>
    <div class="package">
        <img class="package-logo" src="/assets/img/packages/OptimalControlProblems.svg" alt="Logo of OptimalControlProblems.jl">
        <h3>OptimalControlProblems.jl</h3>
        <p><strong>The collection.</strong> Optimal control problems for testing and benchmarking, written with OptimalControl, JuMP or ModelingToolkit.</p>
        <p class="package-start">Start here to find problems that are ready to solve.</p>
        <p class="package-links"><a href="https://control-toolbox.org/OptimalControlProblems.jl" target="_self">Documentation</a> <a href="https://github.com/control-toolbox/OptimalControlProblems.jl" target="_blank" rel="noopener">Repository</a></p>
    </div>
</div>

<p class="packages-credit">The three logos are derived from the <a href="https://github.com/JuliaLang/julia-logo-graphics" target="_blank" rel="noopener">Julia logo</a>, © Stefan Karpinski, with changes, and are under the same licence, <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a> (<a href="/assets/img/packages/LICENSE-LOGO.txt">details</a>).</p>

## Resources

<div class="resources">
    <a class="resource" href="https://control-toolbox.org/Tutorials.jl" target="_self"><strong>Tutorials</strong><span>Step-by-step tutorials to learn the ecosystem.</span></a>
    <a class="resource" href="https://control-toolbox.org/Applications.jl" target="_self"><strong>Applications</strong><span>Applications built on the toolbox.</span></a>
    <a class="resource" href="/contributors"><strong>Contributors</strong><span>The people behind the ecosystem.</span></a>
    <a class="resource" href="/citations"><strong>Citations</strong><span>Works citing our packages, and how to cite them.</span></a>
</div>

## Partners and Fundings

The control-toolbox ecosystem is an outcome of a research initiative supported by the [Inria Centre at Université Côte d'Azur](https://www.inria.fr/en/inria-centre-universite-cote-azur) and the [Labex CIMI (Centre International de Mathématiques et Informatique de Toulouse) at Université de Toulouse](https://www.cimi.univ-toulouse.fr/fr/).

<div class="partners">
    <a class="partner" target="_blank" rel="noopener" href="https://www.univ-toulouse.fr"><img src="/assets/img/logo-univ-toulouse.png" alt="Université de Toulouse" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.cimi.univ-toulouse.fr/en"><img src="/assets/img/logo-cimi.png" alt="Labex CIMI, Centre International de Mathématiques et Informatique de Toulouse" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.irit.fr"><img src="/assets/img/logo-irit.png" alt="IRIT, Institut de Recherche en Informatique de Toulouse" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.cnrs.fr"><img src="/assets/img/logo-cnrs.svg" alt="CNRS" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://math.univ-cotedazur.fr"><img src="/assets/img/logo-ljad.jpeg" alt="Laboratoire J. A. Dieudonné" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.inria.fr"><img src="/assets/img/inria.svg" alt="Inria" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.univ-cotedazur.fr"><img src="/assets/img/Logo-univ-nice-cote-dazur.svg" alt="Université Côte d'Azur" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.uchicago.edu"><img src="/assets/img/logo-uchicago.svg" alt="The University of Chicago" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://www.anl.gov"><img src="/assets/img/logo-argonne.svg" alt="Argonne National Laboratory" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://jlesc.github.io"><img src="/assets/img/logo-jlesc.jpg" alt="JLESC, Joint Laboratory for Extreme Scale Computing" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://anr.fr"><img src="/assets/img/anr-logo.jpg" alt="ANR, Agence Nationale de la Recherche" /></a>
    <a class="partner" target="_blank" rel="noopener" href="https://pde-ai.math.cnrs.fr"><img src="/assets/img/fr2030ia.png" alt="France 2030, PEPR IA" /></a>
</div>

## Legacy

The control-toolbox ecosystem is a sequel to previous developments, notably Bocop (direct methods) and [Hampath](https://gitlab.inria.fr/ct/hampath/-/blob/master/README.md) (indirect methods). See also the [ct gallery](https://ct.gitlabpages.inria.fr/gallery), a gallery of examples.

</div>
