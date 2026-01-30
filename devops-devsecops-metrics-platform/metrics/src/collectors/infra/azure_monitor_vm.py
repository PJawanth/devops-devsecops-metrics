"""
Azure VM Metrics Collector
Collects VM metrics (CPU, memory, disk, network) from Azure Monitor.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class AzureVMMetricsCollector(BaseCollector):
    """Collector for Azure Virtual Machine metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.subscription_id = config.get("subscription_id")
        self.resource_group = config.get("resource_group")
        
        self._metrics_client = None
        self._compute_client = None
    
    async def _get_clients(self):
        """Initialize Azure clients lazily."""
        if self._metrics_client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.mgmt.monitor import MonitorManagementClient
                from azure.mgmt.compute import ComputeManagementClient
                
                credential = DefaultAzureCredential()
                
                if self.subscription_id:
                    self._metrics_client = MonitorManagementClient(credential, self.subscription_id)
                    self._compute_client = ComputeManagementClient(credential, self.subscription_id)
            except Exception as e:
                self.logger.error(f"Failed to initialize Azure clients: {e}")
                raise
        
        return self._metrics_client, self._compute_client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect VM metrics from Azure Monitor.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            Dictionary containing VM metrics
        """
        if not self.subscription_id:
            return {"error": "No subscription ID configured"}
        
        try:
            await self._get_clients()
        except Exception as e:
            return {"error": str(e)}
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "subscription_id": self.subscription_id,
        }
        
        try:
            # Get list of VMs
            vms = await self._list_vms()
            results["vm_count"] = len(vms)
            results["vms"] = []
            
            # Collect metrics for each VM
            for vm in vms:
                vm_metrics = await self._collect_vm_metrics(vm, hours)
                results["vms"].append(vm_metrics)
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results["vms"])
            
        except Exception as e:
            self.logger.error(f"Error collecting VM metrics: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _list_vms(self) -> List[Dict[str, Any]]:
        """List all VMs in the subscription/resource group."""
        vms = []
        
        try:
            if self.resource_group:
                vm_list = self._compute_client.virtual_machines.list(self.resource_group)
            else:
                vm_list = self._compute_client.virtual_machines.list_all()
            
            for vm in vm_list:
                vms.append({
                    "id": vm.id,
                    "name": vm.name,
                    "location": vm.location,
                    "resource_group": vm.id.split("/")[4] if vm.id else None,
                    "vm_size": vm.hardware_profile.vm_size if vm.hardware_profile else None,
                    "os_type": vm.storage_profile.os_disk.os_type if vm.storage_profile and vm.storage_profile.os_disk else None,
                    "provisioning_state": vm.provisioning_state,
                })
        except Exception as e:
            self.logger.error(f"Error listing VMs: {e}")
        
        return vms
    
    async def _collect_vm_metrics(self, vm: Dict[str, Any], hours: int) -> Dict[str, Any]:
        """Collect metrics for a single VM."""
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        timespan = f"{start_time.isoformat()}/{end_time.isoformat()}"
        
        metrics_to_collect = [
            "Percentage CPU",
            "Available Memory Bytes",
            "Disk Read Bytes",
            "Disk Write Bytes",
            "Network In Total",
            "Network Out Total",
        ]
        
        vm_metrics = {
            "name": vm["name"],
            "resource_group": vm["resource_group"],
            "vm_size": vm["vm_size"],
            "metrics": {},
        }
        
        try:
            response = self._metrics_client.metrics.list(
                resource_uri=vm["id"],
                timespan=timespan,
                interval="PT1H",
                metricnames=",".join(metrics_to_collect),
                aggregation="Average,Maximum,Minimum",
            )
            
            for metric in response.value:
                metric_name = metric.name.value
                metric_data = {
                    "unit": metric.unit,
                    "time_series": [],
                }
                
                for ts in metric.timeseries or []:
                    for data_point in ts.data or []:
                        if data_point.average is not None:
                            metric_data["time_series"].append({
                                "timestamp": data_point.time_stamp.isoformat() if data_point.time_stamp else None,
                                "average": data_point.average,
                                "maximum": data_point.maximum,
                                "minimum": data_point.minimum,
                            })
                
                # Calculate aggregates
                if metric_data["time_series"]:
                    values = [d["average"] for d in metric_data["time_series"] if d.get("average")]
                    if values:
                        metric_data["aggregates"] = {
                            "avg": round(sum(values) / len(values), 2),
                            "max": round(max(values), 2),
                            "min": round(min(values), 2),
                        }
                
                vm_metrics["metrics"][metric_name] = metric_data
            
            # Add health status
            vm_metrics["health"] = self._evaluate_vm_health(vm_metrics["metrics"])
            
        except Exception as e:
            self.logger.error(f"Error collecting metrics for VM {vm['name']}: {e}")
            vm_metrics["error"] = str(e)
        
        return vm_metrics
    
    def _evaluate_vm_health(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate VM health based on metrics."""
        issues = []
        
        # Check CPU
        cpu = metrics.get("Percentage CPU", {}).get("aggregates", {})
        cpu_avg = cpu.get("avg", 0)
        if cpu_avg > 80:
            issues.append(f"High CPU: {cpu_avg}%")
        
        # Check memory (Available Memory Bytes - need to compare with total)
        # This is simplified - in reality you'd need total memory to calculate %
        
        status = "healthy"
        if len(issues) > 0:
            status = "warning" if len(issues) == 1 else "critical"
        
        return {
            "status": status,
            "cpu_avg_pct": cpu_avg,
            "issues": issues,
        }
    
    def _calculate_summary(self, vms: List[Dict]) -> Dict[str, Any]:
        """Calculate summary of all VM metrics."""
        if not vms:
            return {"vm_count": 0, "health_status": "unknown"}
        
        total_vms = len(vms)
        healthy_vms = len([v for v in vms if v.get("health", {}).get("status") == "healthy"])
        warning_vms = len([v for v in vms if v.get("health", {}).get("status") == "warning"])
        critical_vms = len([v for v in vms if v.get("health", {}).get("status") == "critical"])
        
        # Calculate average CPU across all VMs
        cpu_values = [
            v.get("health", {}).get("cpu_avg_pct", 0) for v in vms
        ]
        avg_cpu = sum(cpu_values) / len(cpu_values) if cpu_values else 0
        
        # Determine overall health
        if critical_vms > 0:
            overall_health = "critical"
        elif warning_vms > 0:
            overall_health = "warning"
        else:
            overall_health = "healthy"
        
        return {
            "vm_count": total_vms,
            "healthy_vms": healthy_vms,
            "warning_vms": warning_vms,
            "critical_vms": critical_vms,
            "avg_cpu_pct": round(avg_cpu, 2),
            "health_status": overall_health,
        }
