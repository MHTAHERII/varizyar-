(function () {
  "use strict";

  if (
    !window.wc ||
    !window.wc.wcBlocksRegistry ||
    !window.wc.wcSettings ||
    !window.wp ||
    !window.wp.element
  ) {
    return;
  }

  var registerPaymentMethod = window.wc.wcBlocksRegistry.registerPaymentMethod;
  var getSetting = window.wc.wcSettings.getSetting;
  var createElement = window.wp.element.createElement;
  var decodeEntities =
    (window.wp.htmlEntities && window.wp.htmlEntities.decodeEntities) ||
    function (str) {
      return str;
    };

  var settings = getSetting("varizyar_data", {});
  var title = decodeEntities(
    settings.title || "کارت‌به‌کارت خودکار (واریزیار)"
  );
  var description = decodeEntities(
    settings.description ||
      "مبلغ یکتای سفارش را کارت‌به‌کارت کنید تا سفارش شما بلافاصله خودکار تأیید شود."
  );

  function Content() {
    return createElement(
      "div",
      { dir: "rtl", style: { fontSize: "13px", lineHeight: "1.7" } },
      description
    );
  }

  function Label(props) {
    var PaymentMethodLabel = props.components.PaymentMethodLabel;
    return createElement(PaymentMethodLabel, { text: title });
  }

  registerPaymentMethod({
    name: "varizyar",
    label: createElement(Label, null),
    content: createElement(Content, null),
    edit: createElement(Content, null),
    canMakePayment: function () {
      return true;
    },
    ariaLabel: title,
    supports: {
      features: settings.supports || ["products"],
    },
  });
})();
