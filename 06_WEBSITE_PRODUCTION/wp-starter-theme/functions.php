<?php
/**
 * THIETKEVIP WordPress Child Theme Starter – Security & Core Web Vitals Hardening (A07 / WF08).
 * Drop into wp-content/themes/astra-child-tkv/functions.php on staging ONLY.
 */
if (!defined('ABSPATH')) {
    exit;
}

// 1. Remove unnecessary WordPress head clutter (security & HTML size reduction)
remove_action('wp_head', 'wp_generator');
remove_action('wp_head', 'wlwmanifest_link');
remove_action('wp_head', 'rsd_link');
remove_action('wp_head', 'wp_shortlink_wp_head');

// 2. Enforce viewport meta if parent theme omits it (fixes MOB-VIEWPORT)
add_action('wp_head', function () {
    echo '<meta name="viewport" content="width=device-width, initial-scale=1">' . "\n";
}, 1);

// 3. Prioritize hero/featured LCP image above the fold (fixes CWV-LCP-POOR)
add_filter('wp_get_attachment_image_attributes', function ($attr, $attachment, $size) {
    if (is_front_page() && !empty($attr['class']) && strpos($attr['class'], 'tkv-hero-img') !== false) {
        $attr['loading'] = 'eager';
        $attr['fetchpriority'] = 'high';
        $attr['decoding'] = 'sync';
    }
    return $attr;
}, 10, 3);

// 4. Security headers for staging/production
add_action('send_headers', function () {
    header('X-Content-Type-Options: nosniff');
    header('X-Frame-Options: SAMEORIGIN');
    header('Referrer-Policy: strict-origin-when-cross-origin');
});
