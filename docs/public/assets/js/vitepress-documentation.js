/* control-toolbox.org — VitePress global navigation */
(function () {
    function inject() {
        if (document.getElementById('ct-banner')) return;
        var banner = document.createElement('nav');
        banner.id = 'ct-banner';
        // vp-raw: opt the banner links out of VitePress's same-origin click
        // interception (its router would preventDefault and fail to resolve
        // paths outside this docs site, e.g. /OptimalControl.jl).
        banner.className = 'vp-raw';
        banner.innerHTML =
            '<a class="ct-brand" href="https://control-toolbox.org/">' +
                '<img src="https://control-toolbox.org/assets/img/ct-logo-white.svg" alt="control-toolbox">' +
            '</a>' +
            '<div class="ct-links" id="ct-links">' +
                '<a href="https://control-toolbox.org/OptimalControlModels.jl">Models</a>' +
                '<a href="https://control-toolbox.org/OptimalControl.jl">Solver</a>' +
                '<a href="https://control-toolbox.org/OptimalControlProblems.jl">Problems</a>' +
                '<a href="https://control-toolbox.org/Tutorials.jl">Tutorials</a>' +
                '<a href="https://control-toolbox.org/Applications.jl">Applications</a>' +
                '<div class="ct-dropdown" id="ct-citing">' +
                    '<button type="button" class="ct-dropdown-label" aria-expanded="false">Citing</button>' +
                    '<div class="ct-dropdown-items">' +
                        '<a href="https://control-toolbox.org/OptimalControl.jl/stable/#Citing-us">OptimalControl</a>' +
                        '<a href="https://control-toolbox.org/OptimalControlProblems.jl/stable/#Citing-us">OptimalControlProblems</a>' +
                        '<a href="https://control-toolbox.org/citations">Works citing us</a>' +
                    '</div>' +
                '</div>' +
                '<a href="https://github.com/control-toolbox" target="_blank" rel="noopener">GitHub</a>' +
                '<a href="https://control-toolbox.org/contributors">Contributors</a>' +
            '</div>' +
            '<button id="ct-toggler" aria-label="Toggle navigation">' +
                '<span class="ct-hamburger-container">' +
                    '<span class="ct-hamburger-top"></span>' +
                    '<span class="ct-hamburger-middle"></span>' +
                    '<span class="ct-hamburger-bottom"></span>' +
                '</span>' +
            '</button>';
        var app = document.getElementById('app');
        if (app) app.parentNode.insertBefore(banner, app);

        document.getElementById('ct-toggler').addEventListener('click', function () {
            this.classList.toggle('ct-toggler-active');
            document.getElementById('ct-links').classList.toggle('ct-links-open');
        });

        /* a click on "Citing" opens or closes its menu, a click anywhere else closes it */
        var citing = document.getElementById('ct-citing');
        var label = citing.querySelector('.ct-dropdown-label');
        document.addEventListener('click', function (event) {
            var open = event.target === label && !citing.classList.contains('ct-dropdown-open');
            citing.classList.toggle('ct-dropdown-open', open);
            label.setAttribute('aria-expanded', open);
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', inject);
    } else {
        inject();
    }
}());

window.onload = function() {

    /* google analytics */
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', 'G-J27VDFHJW2');

    /* ct favicon, unless the package has its own icon */
    if (!document.querySelector('link[rel~="icon"]')) {
        var favicon = document.createElement('link');
        favicon.type = 'image/x-icon';
        favicon.rel = 'icon';
        favicon.href = 'https://control-toolbox.org/assets/img/ct-logo.svg';
        document.head.appendChild(favicon);
    }

    /* the links "Citing" of the top bars use the anchor of Documenter; click on the anchor
       of the heading, so that VitePress scrolls below its fixed bars, after replacing the
       address, so that the button Back does not return to #Citing-us */
    function goToCiting() {
        var citing = document.querySelector('#home-citing a.header-anchor');
        if (location.hash === '#Citing-us' && citing) {
            history.replaceState(history.state, '', '#home-citing');
            citing.click();
        }
    }
    goToCiting();
    window.addEventListener('hashchange', goToCiting);

    /* modify copyright text */
    var copyrightElement = document.querySelector('.VPFooter .copyright');
    if (copyrightElement) {
        copyrightElement.innerHTML = "© Copyright 2026 control-toolbox.";
    }

};