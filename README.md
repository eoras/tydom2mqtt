# tydom2MQTT

![License](https://img.shields.io/github/license/eoras/tydom2mqtt)

![](docs/tydom2mqtt_logo_250.png)

> **Deltadore Tydom to MQTT Bridge**

Fork of [koleos6/tydom2mqtt](https://github.com/koleos6/tydom2mqtt), itself a
fork of [tydom2mqtt/tydom2mqtt](https://github.com/tydom2mqtt/tydom2mqtt)
(originally fmartinou/tydom2mqtt), kept working with the current Delta Dore
firmwares.

## Home Assistant

Install it as a Home Assistant app (add-on) from
[eoras/hassio-addons](https://github.com/eoras/hassio-addons):

[![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Feoras%2Fhassio-addons)

## Docker

```bash
docker run -it --rm \
  -e TYDOM_MAC="001A25123456" -e TYDOM_IP="192.168.1.20" \
  -v tydom2mqtt-data:/data \
  ghcr.io/eoras/tydom2mqtt:latest
```

On the first start, press the button on the Tydom hub when the log asks for
it: the local password is read and kept in `/data`.

See the [documentation](docs/introduction/README.md) for every setting.

## Contact & Support

- Create a [GitHub issue](https://github.com/eoras/tydom2mqtt/issues) for bug reports, feature requests, or questions

## Developer guide
[Please find here the developer guide](DEV.md)

## Changelog
[Please find here the changelog](docs/changelog/README.md)

## License

This project is licensed under the [MIT license](LICENSE).
