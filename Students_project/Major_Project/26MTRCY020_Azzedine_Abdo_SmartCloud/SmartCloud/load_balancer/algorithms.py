
class LoadBalancerAlgorithms:

    def __init__(self):
        self.round_robin_index = 0
        self.weighted_index = 0
        self.current_weights = {}

    # =====================================
    # VALIDATION
    # =====================================

    @staticmethod
    def _get_weight(server):

        try:
            weight = int(server.get("weight", 1))
        except (TypeError, ValueError):
            weight = 1

        return max(1, weight)

    @staticmethod
    def _get_connections(server):

        try:
            connections = int(
                server.get("connections", 0)
            )
        except (TypeError, ValueError):
            connections = 0

        return max(0, connections)

    # =====================================
    # ROUND ROBIN
    # =====================================

    def round_robin(self, servers):

        if not servers:
            return None

        index = self.round_robin_index % len(servers)

        selected = servers[index]

        self.round_robin_index = (
            self.round_robin_index + 1
        ) % len(servers)

        return selected

    # =====================================
    # LEAST CONNECTIONS
    # =====================================

    def least_connections(self, servers):

        if not servers:
            return None

        return min(
            servers,
            key=lambda server: (
                self._get_connections(server),
                -self._get_weight(server),
                str(server.get("id", ""))
            )
        )

    # =====================================
    # WEIGHTED ROUND ROBIN
    # =====================================

    def weighted_round_robin(self, servers):

        if not servers:
            return None

        total_weight = sum(
            self._get_weight(server)
            for server in servers
        )

        if total_weight <= 0:
            return None

        index = self.weighted_index % total_weight

        self.weighted_index = (
            self.weighted_index + 1
        ) % total_weight

        for server in servers:

            weight = self._get_weight(server)

            if index < weight:
                return server

            index -= weight

        return servers[0]

    # =====================================
    # WEIGHTED SMOOTH ROUND ROBIN
    # =====================================

    def weighted_smooth_round_robin(self, servers):

        if not servers:
            return None

        active_ids = {
            str(server.get("id", id(server)))
            for server in servers
        }

        self.current_weights = {
            key: value
            for key, value in self.current_weights.items()
            if key in active_ids
        }

        total_weight = 0
        selected_server = None
        selected_key = None
        highest_weight = None

        for server in servers:

            server_id = str(
                server.get("id", id(server))
            )

            weight = self._get_weight(server)

            total_weight += weight

            current = (
                self.current_weights.get(
                    server_id,
                    0
                )
                + weight
            )

            self.current_weights[server_id] = current

            if (
                highest_weight is None
                or current > highest_weight
            ):

                highest_weight = current
                selected_server = server
                selected_key = server_id

        if selected_server is None:
            return None

        self.current_weights[selected_key] -= (
            total_weight
        )

        return selected_server

    # =====================================
    # SELECT BY POLICY
    # =====================================

    def select(self, servers, policy="weighted"):

        policies = {
            "round_robin": self.round_robin,
            "least_connections": self.least_connections,
            "weighted": self.weighted_round_robin,
            "weighted_round_robin": self.weighted_round_robin,
            "weighted_smooth": self.weighted_smooth_round_robin,
        }

        algorithm = policies.get(policy)

        if algorithm is None:
            raise ValueError(
                f"Unsupported load balancing policy: {policy}"
            )

        return algorithm(servers)
