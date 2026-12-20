FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN go build -o /ingester main.go

FROM alpine:3.20
COPY --from=build /ingester /ingester
EXPOSE 8090
ENV PORT=8090
CMD ["/ingester"]
