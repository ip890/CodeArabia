/*
 * CodeArabia Omega Pro — Google Analytics 4 bootstrap.
 * Set window.CODEARABIA_GA_ID in index.html to the web stream Measurement ID
 * (format: G-XXXXXXXXXX). No network request is made while the placeholder remains.
 */
(function (window, document) {
  'use strict';

  var measurementId = String(window.CODEARABIA_GA_ID || '').trim();
  var validMeasurementId = /^G-[A-Z0-9]+$/i.test(measurementId);

  // Keep the app independent from Analytics when the ID has not been configured.
  if (!validMeasurementId) {
    window.trackCodeArabiaPageView = function () {};
    window.trackCodeArabiaEvent = function () {};
    return;
  }

  window.dataLayer = window.dataLayer || [];
  window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  window.gtag('config', measurementId);

  var tag = document.createElement('script');
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(measurementId);
  document.head.appendChild(tag);

  // CodeArabia is a single-page interface: report internal screen changes as page views.
  window.trackCodeArabiaPageView = function (page) {
    if (!page || typeof window.gtag !== 'function') return;
    var path = window.location.pathname + '#' + String(page);
    window.gtag('event', 'page_view', {
      page_title: 'CodeArabia Omega Pro | ' + String(page),
      page_location: window.location.origin + path,
      page_path: path
    });
  };

  // A small helper for future non-personal product events (never pass names, emails,
  // passwords, tokens, or students' code/content to Analytics).
  window.trackCodeArabiaEvent = function (eventName, parameters) {
    if (!eventName || typeof window.gtag !== 'function') return;
    window.gtag('event', String(eventName), parameters || {});
  };
})(window, document);
